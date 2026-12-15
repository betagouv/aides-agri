import copy
import uuid

from admin_extra_buttons.api import ExtraButtonsMixin, button
from admin_extra_buttons.buttons import StandardButton
from admin_extra_buttons.handlers import ButtonHandler
from django.contrib import admin
from django.contrib.admin.utils import flatten_fieldsets
from django import forms
from django.contrib.admin.templatetags.admin_urls import admin_urlname
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import TextField, Q, Count, QuerySet
from django.http.response import HttpResponseRedirect
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils.safestring import mark_safe
from markdown import markdown
from reversion.admin import VersionAdmin

from admin_concurrency.admin import ConcurrentModelAdmin

from ..models import Aide, Sujet, SpecificiteLocale, Organisme
from ._common import ArrayFieldCheckboxSelectMultiple


class EasyMDEWidget(forms.widgets.Textarea):
    def render(self, name, value, attrs=None, renderer=None):
        if "class" not in attrs.keys():
            attrs["class"] = ""

        attrs["class"] += " easymde-box"

        html = super().render(name, value, attrs, renderer=renderer)

        return mark_safe(html)

    class Media:
        js = ("vendor/easymde.min.js",)
        css = {"all": ("vendor/easymde.min.css",)}


class SujetsMultipleChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj: Sujet):
        return f"{obj.nom_court} ({', '.join([theme.nom_court for theme in obj.themes.all()])})"


class FilteredButton(StandardButton):
    def get_url(self, *args) -> str | None:
        url = super().get_url(*args)
        split = url.split("?")
        url = f"{split[0]}?{self.request.GET.urlencode()}"
        return url


class FilteredButtonHandler(ButtonHandler):
    button_class = FilteredButton


def filtered_button(**kwargs):
    def decorator(func):
        return FilteredButtonHandler(func=func, **kwargs)

    return decorator


class IsOngoingListFilter(admin.SimpleListFilter):
    title = "En cours"

    parameter_name = "is_ongoing"
    VALUE_TRUE = "1"
    VALUE_FALSE = "0"

    def lookups(self, request, model_admin) -> list[tuple[str, str]]:
        return [
            (self.__class__.VALUE_TRUE, "Oui"),
            (self.__class__.VALUE_FALSE, "Non"),
        ]

    def queryset(self, request, queryset):
        if self.value() == self.__class__.VALUE_TRUE:
            return queryset.only_open()
        elif self.value() == self.__class__.VALUE_FALSE:
            return queryset.only_closed()
        else:
            return queryset


class IsParentFilter(admin.SimpleListFilter):
    title = "Est une fiche mère"

    parameter_name = "is_parent"
    VALUE_TRUE = "1"
    VALUE_FALSE = "0"

    def lookups(self, request, model_admin) -> list[tuple[str, str]]:
        return [
            (self.__class__.VALUE_TRUE, "Oui"),
            (self.__class__.VALUE_FALSE, "Non"),
        ]

    def queryset(self, request, queryset: QuerySet) -> QuerySet:
        if self.value() == self.__class__.VALUE_TRUE:
            return queryset.exclude(children=None)
        elif self.value() == self.__class__.VALUE_FALSE:
            return queryset.filter(children=None)
        else:
            return queryset


class IsChildFilter(admin.SimpleListFilter):
    title = "Est une fiche fille"

    parameter_name = "is_child"
    VALUE_TRUE = "1"
    VALUE_FALSE = "0"

    def lookups(self, request, model_admin) -> list[tuple[str, str]]:
        return [
            (self.__class__.VALUE_TRUE, "Oui"),
            (self.__class__.VALUE_FALSE, "Non"),
        ]

    def queryset(self, request, queryset: QuerySet) -> QuerySet:
        if self.value() == self.__class__.VALUE_TRUE:
            return queryset.exclude(parent=None)
        elif self.value() == self.__class__.VALUE_FALSE:
            return queryset.filter(parent=None)
        else:
            return queryset


class SpecificiteLocaleInlineAdmin(admin.TabularInline):
    model = SpecificiteLocale
    fields = ("organisme", "specificites")
    extra = 0
    formfield_overrides = {
        TextField: {"widget": EasyMDEWidget},
    }

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if (
            db_field.name == SpecificiteLocale.organisme.field.name
            and "object_id" in request.resolver_match.kwargs
        ):
            aide = Aide.objects.get(pk=int(request.resolver_match.kwargs["object_id"]))
            if aide.organisme and aide.organisme.has_children:
                kwargs["queryset"] = Organisme.objects.filter(
                    parent__aides=(aide)
                ).order_by("acronyme", "nom")
            elif aide.organisme_instructeur and aide.organisme_instructeur.has_children:
                kwargs["queryset"] = Organisme.objects.filter(
                    parent__aides_instruites=(aide)
                ).order_by("acronyme", "nom")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class AideForm(forms.ModelForm):
    def clean(self):
        cleaned_data = super().clean()
        if (
            "organisme" in cleaned_data
            and "organisme_instructeur" in cleaned_data
            and not cleaned_data["organisme"]
            and not cleaned_data["organisme_instructeur"]
        ):
            raise ValidationError(
                "Au moins un organisme doit être sélectionné (porteur ou instructeur)"
            )
        return cleaned_data


@admin.register(Aide)
class AideAdmin(ExtraButtonsMixin, ConcurrentModelAdmin, VersionAdmin):
    class Media:
        css = {"screen": ["admin/aides/aide/form.css"]}
        js = ["admin/aides/aide/init_easymde.js"]

    actions = ["make_parent_aide_from_existing_aides"]
    list_display = (
        "id",
        "nom",
        "organisme",
        "organisme_instructeur",
        "status",
        "is_published",
        "publication_mode",
        "is_ongoing",
        "priority",
        "ancestors",
        "derivatives",
    )
    list_display_links = ("id", "nom")
    list_select_related = ("organisme", "organisme_instructeur")
    ordering = ("-priority", "nom", "id")
    list_filter = (
        "is_published",
        IsOngoingListFilter,
        "status",
        IsParentFilter,
        IsChildFilter,
        "sujets",
        "sujets__themes",
        "types",
        ("programmes", admin.RelatedOnlyFieldListFilter),
        ("organisme", admin.RelatedOnlyFieldListFilter),
        ("filieres", admin.RelatedOnlyFieldListFilter),
        ("eligibilite_beneficiaires", admin.RelatedOnlyFieldListFilter),
        ("zones_geographiques", admin.RelatedOnlyFieldListFilter),
        ("assigned_to", admin.RelatedOnlyFieldListFilter),
        ("parent", admin.RelatedOnlyFieldListFilter),
    )
    form = AideForm
    autocomplete_fields = (
        "zones_geographiques",
        "organisme",
        "organisme_instructeur",
        "organismes_secondaires",
        "base_juridique",
    )
    readonly_fields = [
        "parent",
        "is_derivable",
        "slug",
        "raw_data",
        "date_created",
        "date_modified",
        "is_published",
        "first_published_at",
        "last_published_at",
        "priority",
        "is_url_descriptif_broken",
        "is_url_demarche_broken",
    ]
    search_fields = ("nom", "promesse")
    fieldsets = [
        (
            "Infos de base",
            {
                "fields": [
                    "nom",
                    "organisme",
                    "organisme_instructeur",
                    "slug",
                    "is_derivable",
                ],
            },
        ),
        (
            "Cycle de vie",
            {
                "classes": ["collapse"],
                "fields": [
                    ("source", "integration_method"),
                    ("priority", "date_target_publication"),
                    ("is_published",),
                    (
                        "date_created",
                        "date_modified",
                        "first_published_at",
                        "last_published_at",
                    ),
                    ("status", "assigned_to", "cc_to"),
                    "bureau_valideur",
                    "raison_desactivation",
                    "internal_comments",
                ],
            },
        ),
        (
            "Priorisation",
            {
                "classes": ["collapse"],
                "fields": [
                    (
                        "importance",
                        "demande_du_pourvoyeur",
                        "is_territoire_en_deploiement",
                    ),
                    ("urgence", "enveloppe_globale", "taille_cible_potentielle"),
                    "is_meconnue",
                ],
            },
        ),
        (
            "Pour publication minimale",
            {
                "classes": ["collapse"],
                "fields": [
                    "types",
                    "filieres",
                    ("couverture_geographique", "zones_geographiques"),
                    "sujets",
                    "eligibilite_beneficiaires",
                    ("eligibilite_effectif_min", "eligibilite_effectif_max"),
                    "recurrence_aide",
                    ("date_debut", "date_fin"),
                    ("url_descriptif", "is_url_descriptif_broken"),
                    ("url_demarche", "is_url_demarche_broken"),
                    "contact",
                ],
            },
        ),
        (
            "Pour publication éditorialisée",
            {
                "classes": ["collapse"],
                "fields": [
                    "promesse",
                    "description_de_base",
                    "description",
                    "exemple_projet",
                    ("montant", "participation_agriculteur"),
                    "etapes",
                    ("conditions", "type_depense"),
                    "eligibilite_cumulable",
                    "base_juridique",
                ],
            },
        ),
        (
            "Autres / Nice-to-have",
            {
                "classes": ["collapse"],
                "fields": [
                    "organismes_secondaires",
                    "programmes",
                ],
            },
        ),
        (
            "Données brutes",
            {"classes": ["collapse"], "fields": ["raw_data"]},
        ),
    ]
    change_form_template = "admin/aides/aide/change_form.html"
    formfield_overrides = {
        TextField: {"widget": EasyMDEWidget},
    }

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(children_count=Count("children"))

    def is_ongoing(self, obj):
        return obj.is_ongoing

    is_ongoing.short_description = "En cours"
    is_ongoing.boolean = True

    def publication_mode(self, obj):
        if obj.is_published:
            return "Édito" if obj.is_complete else "Minimal"
        else:
            return "n/a"

    publication_mode.short_description = "Mode de publication"

    @admin.display(description="Ancêtres")
    def ancestors(self, obj):
        # TODO remplacer l'ID par le code quand il existera
        if obj.parent:
            grandparent = self.ancestors(obj.parent)
            grandparent = grandparent + " &gt; " if grandparent else ""
            return mark_safe(
                f'{grandparent}<a href="{obj.parent_id}">{obj.parent_id}</a>'
            )
        else:
            return ""

    @admin.display(description="Déclinaisons")
    def derivatives(self, obj):
        variants_count = obj.children_count
        if variants_count:
            return mark_safe(
                f'<a href="?parent__id__exact={obj.pk}">Voir les {variants_count}</a>'
            )
        else:
            return ""

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == Aide.sujets.field.name:
            kwargs["form_class"] = SujetsMultipleChoiceField
            kwargs["queryset"] = (
                Sujet.objects.all().order_by("nom_court").prefetch_related("themes")
            )
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    def get_form(self, request, obj=None, change=False, **kwargs):
        form = super().get_form(request, obj=obj, change=change, **kwargs)
        if "eligibilite_etape_avancement_projet" in form.base_fields:
            form.base_fields[
                "eligibilite_etape_avancement_projet"
            ].widget = ArrayFieldCheckboxSelectMultiple(
                choices=Aide.EtatAvancementProjet.choices
            )
        if obj and "status" in form.base_fields:
            if obj.is_derivable:
                statuses_to_remove = (Aide.Status.VALIDATED,)
            else:
                statuses_to_remove = (Aide.Status.TO_BE_DERIVED,)
            form.base_fields["status"].choices = [
                c
                for c in form.base_fields["status"].choices
                if c[0] not in statuses_to_remove
            ]
        return form

    def get_fieldsets(self, request, obj=None):
        if obj:
            fieldsets = copy.deepcopy(self.fieldsets)
            if obj.parent:
                fieldsets[0][1]["fields"].insert(0, "parent")
            if not obj.is_derivable and not obj.parent:
                fieldsets[4][1]["fields"].remove("description_de_base")
            return fieldsets
        elif "parent" in request.GET:
            return [("Infos de base", {"fields": ["parent", "nom", "is_derivable"]})]
        else:
            return [
                (
                    "Infos de base",
                    {
                        "fields": [
                            "nom",
                            "organisme",
                            "organisme_instructeur",
                            "url_descriptif",
                            "is_derivable",
                        ]
                    },
                ),
                self.fieldsets[1],
                self.fieldsets[2],
            ]

    def get_inlines(self, request, obj: Aide | None):
        if obj and (
            obj.organisme
            and obj.organisme.has_children
            or obj.organisme_instructeur
            and obj.organisme_instructeur.has_children
        ):
            return [SpecificiteLocaleInlineAdmin]
        else:
            return []

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        if "parent" in request.GET:
            parent = Aide.objects.get(pk=initial["parent"])
            initial["nom"] = parent.nom
        return initial

    def get_readonly_fields(self, request, obj=None):
        readonly_fields = copy.deepcopy(self.readonly_fields)
        if obj:
            if obj.can_be_published():
                readonly_fields.remove("is_published")
            if obj.parent:
                readonly_fields.extend(
                    [
                        field
                        for field in flatten_fieldsets(
                            self.get_fieldsets(request, obj=obj)
                        )
                        if field
                        not in (
                            "is_derivable",
                            "nom",
                            "status",
                            "is_published",
                            "priority",
                            "couverture_geographique",
                        )
                        and (
                            (
                                not hasattr(getattr(obj.parent, field), "exists")
                                and getattr(obj.parent, field)
                            )
                            or (
                                hasattr(getattr(obj.parent, field), "exists")
                                and getattr(obj.parent, field).exists()
                            )
                        )
                    ]
                )
        else:
            readonly_fields.remove("is_derivable")
            if "parent" in request.GET:
                readonly_fields.remove("parent")
        return readonly_fields

    @staticmethod
    def _derive_aide(aide_id: int, nom: str, is_derivable: bool) -> Aide:
        aide = Aide.objects.get(pk=aide_id)
        parent_pk = aide.pk
        sujets = aide.sujets.all()
        organismes_secondaires = aide.organismes_secondaires.all()
        programmes = aide.programmes.all()
        filieres = aide.filieres.all()
        types = aide.types.all()
        zones_geographiques = aide.zones_geographiques.all()
        bases_juridiques = aide.base_juridique.all()
        aide.pk = None
        aide._state.adding = True
        aide.status = Aide.Status.CHOSEN
        aide.parent_id = parent_pk
        aide.nom = nom
        aide.slug = ""
        aide.sneak_peek_token = uuid.uuid4()
        aide.is_derivable = is_derivable
        aide.save()
        aide.sujets.set(sujets)
        aide.organismes_secondaires.set(organismes_secondaires)
        aide.programmes.set(programmes)
        aide.filieres.set(filieres)
        aide.types.set(types)
        aide.zones_geographiques.set(zones_geographiques)
        aide.base_juridique.set(bases_juridiques)
        return aide

    @button(
        label="Décliner",
        visible=lambda widget: widget.context["original"].is_to_be_derived,
        html_attrs={"class": "addlink"},
        permission="aides.add_aide",
    )
    def derive(self, request, object_id):
        return redirect(f"../../add?parent={object_id}")

    @admin.action(description="Créer une fiche mère à partir de ces aides")
    @transaction.atomic
    def make_parent_aide_from_existing_aides(self, request, queryset):
        parent = Aide.objects.create(
            nom="Fiche mère (nom temporaire à modifier)",
            status=Aide.Status.CHOSEN,
            is_derivable=True,
        )
        first_aide = queryset.first()
        for fieldname in [
            k
            for k, v in queryset.aggregate(
                **{
                    field.name: Count(field.name, distinct=True)
                    for field in Aide.get_derivable_fields()
                }
            ).items()
            if v == 1
        ]:
            if getattr(Aide, fieldname).field.many_to_many:
                getattr(parent, fieldname).set(getattr(first_aide, fieldname).all())
            else:
                setattr(parent, fieldname, getattr(first_aide, fieldname))
        parent.save()
        queryset.update(parent_id=parent.pk)
        self.message_user(
            request, f"L’aide parent {parent.nom} a bien été créée, la voici."
        )
        return HttpResponseRedirect(
            reverse("admin:aides_aide_change", args=[parent.pk])
        )

    @button(
        label="Dupliquer", html_attrs={"class": "addlink"}, permission="aides.add_aide"
    )
    def duplicate(self, request, object_id):
        aide = Aide.objects.get(pk=object_id)
        context = self.get_common_context(request)
        if request.method == "POST":
            new_aide = Aide()
            new_aide.nom = f"{aide.nom} (copie)"
            new_aide.status = Aide.Status.CHOSEN
            new_aide.save()
            for field in request.POST.getlist("fields"):
                if getattr(Aide, field).field.many_to_many:
                    getattr(new_aide, field).set(getattr(aide, field).all())
                else:
                    setattr(new_aide, field, getattr(aide, field))
            new_aide.save()
            return redirect(
                reverse(admin_urlname(context["opts"], "change"), args=[new_aide.pk])
            )
        else:
            context.update(
                {
                    "title": "Dupliquer une aide",
                    "original": aide,
                    "fields": {
                        getattr(Aide, f).field: ", ".join(
                            [str(rel) for rel in getattr(aide, f).all()]
                        )
                        if getattr(Aide, f).field.many_to_many
                        else markdown(getattr(aide, f))
                        if isinstance(getattr(aide, f), str)
                        else getattr(aide, f"get_{f}_display")
                        if getattr(Aide, f).field.choices
                        else getattr(aide, f)
                        for f in self.get_fields(request, aide)
                        if f
                        not in (
                            "nom",
                            "assigned_to",
                            "cc_to",
                            "is_published",
                            "status",
                            "internal_comments",
                            "priority",
                            "slug",
                            "raw_data",
                            "date_created",
                            "date_modified",
                            "first_published_at",
                            "last_published_at",
                        )
                        and (
                            getattr(aide, f).exists()
                            if getattr(Aide, f).field.many_to_many
                            else getattr(aide, f)
                        )
                    },
                }
            )
            return TemplateResponse(request, "admin/aides/aide/duplicate.html", context)

    @button(label="Vue Kanban", permission="aides.view_aide")
    def dashboard(self, request):
        context = self.get_common_context(request)
        q_filter = Q()
        if parent_id := request.GET.get("parent", None):
            q_filter = q_filter & Q(parent_id=parent_id)
        context.update(
            {
                "title": "Vue des aides en Kanban",
                "aides_by_status": {
                    status.label: Aide.objects.filter(status=status)
                    .filter(q_filter)
                    .select_related("organisme", "assigned_to", "parent")
                    .order_by("date_target_publication", "-priority")
                    for status in Aide.Status
                    if status not in (Aide.Status.ARCHIVED,)
                },
            }
        )
        if request.GET.get("mine", None):
            for status, qs in context["aides_by_status"].items():
                context["aides_by_status"][status] = qs.filter(assigned_to=request.user)
        if request.GET.get("unpublished", None):
            for status, qs in context["aides_by_status"].items():
                context["aides_by_status"][status] = qs.filter(is_published=False)
        return TemplateResponse(request, "admin/aides/aide/dashboard.html", context)

    @filtered_button(label="Exporter en CSV", permission="aides.view_aide")
    def export_csv(self, request):
        from ..tasks import export_aides_to_csv_and_send_by_mail

        export_aides_to_csv_and_send_by_mail.enqueue(
            list(
                self.get_changelist_instance(request)
                .get_queryset(request)
                .values_list("pk", flat=True)
                .iterator(chunk_size=20)
            ),
            (
                request.GET.urlencode()
                .replace("&", "-")
                .replace("=", "_")
                .replace("__exact", "")
            ),
            request.user.email,
        )
        self.message_user(
            request,
            f"L’export a bien été demandé, il sera envoyé par mail à {request.user.email}.",
        )

    def response_post_save_change(self, request, obj):
        if "_save_and_back_to_dashboard" in request.POST:
            return HttpResponseRedirect(reverse("admin:aides_aide_dashboard"))
        else:
            return super().response_post_save_change(request, obj)

    def save_form(self, request, form, change):
        if not change and "parent" in form.cleaned_data:
            return self._derive_aide(
                form.cleaned_data["parent"].pk,
                form.cleaned_data["nom"],
                form.cleaned_data["is_derivable"],
            )
        else:
            return super().save_form(request, form, change)

    def _apply_field_changes_to_children(self, aide: Aide):
        for child in aide.children.all():
            for field in aide.derivable_fields:
                setattr(child, field.name, getattr(aide, field.name))
            child.save()
            self._apply_field_changes_to_children(child)

    def _apply_m2m_changes_to_children(self, aide: Aide):
        for child in aide.children.all():
            for field in aide.derivable_m2m_relationships:
                getattr(child, field.name).set(getattr(aide, field.name).all())
            child.save()
            self._apply_m2m_changes_to_children(child)

    def save_model(self, request, obj: Aide, *args) -> None:
        super().save_model(request, obj, *args)
        self._apply_field_changes_to_children(obj)

    def save_related(
        self, request, form: forms.BaseModelForm, formsets, change
    ) -> None:
        if not change:
            return
        super().save_related(request, form, formsets, change)
        obj: Aide = form.instance
        self._apply_m2m_changes_to_children(obj)
