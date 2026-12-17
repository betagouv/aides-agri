import factory

from aides import models


class OrganismeFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = models.Organisme
        skip_postgeneration_save = True

    id_annuaire_service_public = ""
    parent = None
    nom = factory.Sequence(lambda n: f"Organisme {n}")
    illustration = b""
    is_masa = False
    secteurs = []

    @factory.post_generation
    def with_illustration(obj, create, value, **kwargs):
        if not create or not value:
            return
        obj.illustration = b"dfgdfgdfg"
        obj.save()
        obj.refresh_from_db()

    @factory.post_generation
    def with_zone_geographique(obj, create, value, **kwargs):
        if not create or not value:
            return
        obj.zones_geographiques.set({value})


class ThemeFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = models.Theme

    nom = factory.Sequence(lambda n: f"Thème {n}")
    nom_court = factory.Sequence(lambda n: f"Thème {n}")
    is_prioritaire = False
    urgence = False
    published = False


class SujetFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = models.Sujet
        skip_postgeneration_save = True

    nom = factory.Sequence(lambda n: f"Sujet {n}")
    nom_court = factory.Sequence(lambda n: f"Sujet {n}")
    published = False

    @factory.post_generation
    def with_themes(obj, create, value: int, **kwargs):
        if not create or not value:
            return
        for i in range(0, value):
            obj.themes.add(ThemeFactory.create())

    @factory.post_generation
    def with_given_theme(obj, create, value: int, **kwargs):
        if not create or not value:
            return
        obj.themes.set([value])


class FiliereFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = models.Filiere

    nom = factory.Sequence(lambda n: f"Filière {n}")
    published = False


class BeneficiairesFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = models.Beneficiaires

    nom = factory.Sequence(lambda n: f"Bénéficiaires {n}")
    libelle = factory.Sequence(lambda n: f"Libellé Bénéficiaires {n}")


class TypeFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = models.Type

    nom = factory.Sequence(lambda n: f"Type d'aide {n}")
    description = factory.Faker("sentence")
    score_priorite_aides = 1


class ZoneGeographiqueFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = models.ZoneGeographique

    type = models.ZoneGeographique.Type.REGION
    nom = factory.Sequence(lambda n: f"Zone Geographique {n}")
    code = factory.Sequence(lambda n: str(n))
    parent = None
    is_metropole = True


class AideFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = models.Aide
        skip_postgeneration_save = True

    class Params:
        published = factory.Trait(
            status=models.Aide.Status.VALIDATED, is_published=True
        )

    nom = factory.Sequence(lambda n: f"Aide {n}")
    description = ""
    organisme = None
    organisme_instructeur = None
    status = models.Aide.Status.TODO
    is_published = False
    first_published_at = None
    date_target_publication = None
    url_descriptif = ""
    couverture_geographique = models.Aide.CouvertureGeographique.NATIONAL
    is_derivable = False
    importance = models.Aide.Importance.BASE
    urgence = models.Aide.Urgence.MEDIUM
    enveloppe_globale = 0
    demande_du_pourvoyeur = False
    taille_cible_potentielle = 0
    is_meconnue = False
    is_filiere_sous_representee = False
    is_territoire_en_deploiement = False
    date_fin = None
    parent = None

    @factory.post_generation
    def with_given_type(obj, create, value, **kwargs):
        if not value or not create:
            return
        obj.types.set([value])

    @factory.post_generation
    def with_given_sujet(obj, create, value, **kwargs):
        if not value or not create:
            return
        obj.sujets.set([value])

    @factory.post_generation
    def with_parent(obj, create, value, **kwargs):
        if not value or not create:
            return
        if value is True:
            obj.parent = AideFactory.create(
                nom=f"Parent of {obj.nom}",
                organisme=obj.organisme,
                status=models.Aide.Status.VALIDATED,
                is_published=True,
            )
        else:
            obj.parent = value
        obj.save()

    @factory.post_generation
    def with_given_zone_geographique(
        obj, create, value: models.ZoneGeographique, **kwargs
    ):
        if not value or not create:
            return
        if value.type == models.ZoneGeographique.Type.REGION:
            obj.couverture_geographique = models.Aide.CouvertureGeographique.REGIONAL
        elif value.type == models.ZoneGeographique.Type.DEPARTEMENT:
            obj.couverture_geographique = (
                models.Aide.CouvertureGeographique.DEPARTEMENTAL
            )
        elif value.type == models.ZoneGeographique.Type.COM:
            obj.couverture_geographique = models.Aide.CouvertureGeographique.OUTRE_MER
        else:
            raise ValueError("Type de zone géographique non géré pour l’instant")
        obj.save()
        obj.zones_geographiques.set([value])

    @factory.post_generation
    def with_given_filiere(obj, create, value, **kwargs):
        if not value or not create:
            return
        obj.filieres.set([value])


class PublishedAideFactory(AideFactory):
    published = True


class SpecificiteLocaleFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = models.SpecificiteLocale
        skip_postgeneration_save = True

    aide = None
    organisme = None
    specificites = factory.Faker("sentence")
