import pytest
from django.urls import reverse
from pytest_factoryboy import LazyFixture

from aides.models import Aide


@pytest.mark.django_db
def test_aide_detail_not_published(client, aide):
    # GIVEN an unpublished Aide and an anonymous client
    assert not aide.is_published
    # WHEN calling its public URL
    res = client.get(reverse("aides:aide", args=[aide.pk, aide.slug]))
    # THEN get a 404
    assert res.status_code == 404


@pytest.mark.django_db
def test_aide_detail_not_published_logged_as_admin(admin_client, aide):
    # GIVEN an unpublished Aide and an admin client
    assert not aide.is_published
    client = admin_client
    # WHEN calling its public URL
    res = client.get(reverse("aides:aide", args=[aide.pk, aide.slug]))
    # THEN get a 200
    assert res.status_code == 200


@pytest.mark.django_db
def test_aide_detail_published(client, aide_published):
    # GIVEN a published Aide and an anonymous client
    aide = aide_published
    assert aide.is_published
    # WHEN calling its public URL
    res = client.get(reverse("aides:aide", args=[aide.pk, aide.slug]))
    # THEN get a 200
    assert res.status_code == 200


@pytest.mark.django_db
def test_aide_detail_was_once_published(client, aide_was_once_published):
    # GIVEN a non-published Aide that was once published
    aide = aide_was_once_published
    assert not aide.is_published
    assert aide.was_once_published

    # WHEN calling its public URL
    res = client.get(reverse("aides:aide", args=[aide.pk, aide.slug]))

    # THEN get a 410 displaying a nice message instead of the Aides content or a useless default 404
    assert res.status_code == 410
    assert (
        '<h2 class="fr-alert__title">Ce contenu n’existe plus</h2>'
        in res.content.decode("utf-8")
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "organisme_with_departement__parent", [LazyFixture("organisme")]
)
@pytest.mark.parametrize("specificite_locale__aide", [LazyFixture("aide_published")])
def test_aide_detail_published_with_no_chosen_departement(
    client, aide_published, organisme_with_departement, specificite_locale
):
    # GIVEN:
    # - An anonymous client
    # - An Organisme having a departemental child
    # - A published Aide with a specificite_locale
    aide = aide_published
    assert aide.is_published
    assert aide.organisme == organisme_with_departement.parent
    assert aide.specificites_locales.count() == 1
    assert aide.specificites_locales.first().organisme.parent == aide.organisme

    # WHEN calling the Aides public URL without setting a departement in querystring
    res = client.get(reverse("aides:aide", args=[aide.pk, aide.slug]))

    # THEN get a 200 and the related Organisme illustration
    # AND a form is displayed to choose among available specificites_locales
    assert res.status_code == 200
    assert res.context["illustration_url"] == aide.organisme.get_illustration_url()
    assert not res.context["specificites_locales"]
    assert res.context["specificites_locales_departements"]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "organisme_with_departement__parent", [LazyFixture("organisme")]
)
@pytest.mark.parametrize("specificite_locale__aide", [LazyFixture("aide_published")])
def test_aide_detail_published_with_chosen_departement(
    client, aide_published, organisme_with_departement, specificite_locale
):
    # GIVEN:
    # - An anonymous client
    # - An Organisme having a departemental child
    # - A published Aide with a specificite_locale
    aide = aide_published
    assert aide.is_published
    assert aide.organisme == organisme_with_departement.parent
    assert aide.specificites_locales.count() == 1
    assert aide.specificites_locales.first().organisme.parent == aide.organisme
    departement = organisme_with_departement.zones_geographiques.first()

    # WHEN calling the Aides public URL without setting a departement in querystring
    res = client.get(
        reverse(
            "aides:aide",
            args=[aide.pk, aide.slug],
            query={"departement": departement.code},
        )
    )

    # THEN get a 200 and:
    # - NOT the related Organisme illustration
    # - BUT the related Organisme departemental child's illustration
    # - AND the specificite_locale is displayed
    assert res.status_code == 200
    assert res.context["illustration_url"] != aide.organisme.get_illustration_url()
    assert (
        res.context["illustration_url"]
        == organisme_with_departement.get_illustration_url()
    )
    assert res.context["specificites_locales"] == specificite_locale


@pytest.mark.django_db
@pytest.mark.parametrize("organisme_with_region__parent", [LazyFixture("organisme")])
@pytest.mark.parametrize(
    "specificite_locale_region__aide", [LazyFixture("aide_published")]
)
def test_aide_detail_published_with_regional_specifics_no_departement_chosen(
    client,
    aide_published,
    organisme_with_region,
    zone_geographique_departement_13,
    specificite_locale_region,
):
    # GIVEN:
    # - An anonymous client
    # - An Organisme having a regional child
    # - A published Aide with a specificite_locale
    aide = aide_published
    assert aide.is_published
    assert aide.organisme == organisme_with_region.parent
    assert aide.specificites_locales.count() == 1
    assert aide.specificites_locales.first().organisme.parent == aide.organisme

    # WHEN calling the Aides public URL without setting a departement in querystring
    res = client.get(reverse("aides:aide", args=[aide.pk, aide.slug]))

    # THEN get a 200 and the related Organisme illustration
    # AND a form is displayed to choose among available specificites_locales
    assert res.status_code == 200
    assert res.context["illustration_url"] == aide.organisme.get_illustration_url()
    assert not res.context["specificites_locales"]
    assert res.context["specificites_locales_departements"]
    assert [0, zone_geographique_departement_13.code] == [
        option["value"] for option in res.context["specificites_locales_departements"]
    ]


@pytest.mark.django_db
@pytest.mark.parametrize("organisme_with_region__parent", [LazyFixture("organisme")])
@pytest.mark.parametrize(
    "specificite_locale_region__aide", [LazyFixture("aide_published")]
)
def test_aide_detail_published_with_regional_specifics_and_chosen_departement(
    client,
    aide_published,
    organisme_with_region,
    zone_geographique_departement_13,
    specificite_locale_region,
):
    # GIVEN:
    # - An anonymous client
    # - An Organisme having a regional child
    # - A published Aide with a specificite_locale
    aide = aide_published
    assert aide.is_published
    assert aide.organisme == organisme_with_region.parent
    assert aide.specificites_locales.count() == 1
    assert aide.specificites_locales.first().organisme.parent == aide.organisme
    departement = zone_geographique_departement_13

    # WHEN calling the Aides public URL without setting a departement in querystring
    res = client.get(
        reverse(
            "aides:aide",
            args=[aide.pk, aide.slug],
            query={"departement": departement.code},
        )
    )

    # THEN get a 200 and:
    # - NOT the related Organisme illustration
    # - BUT the related Organisme departemental child's illustration
    # - AND the specificite_locale is displayed
    assert res.status_code == 200
    assert res.context["organisme_for_departement"] != aide.organisme
    assert res.context["illustration_url"] != aide.organisme.get_illustration_url()
    assert (
        res.context["illustration_url"] == organisme_with_region.get_illustration_url()
    )
    assert res.context["specificites_locales"] == specificite_locale_region


@pytest.mark.django_db
def test_parent_aide_detail_published(client, aide_published_with_parent):
    # GIVEN a published Aide with a parent and an anonymous client
    aide = aide_published_with_parent
    assert aide.is_published
    assert aide.parent
    assert aide.parent.is_published
    assert aide.parent.children.exists()
    # WHEN calling its public URL
    aide_url = reverse("aides:aide", args=[aide.pk, aide.slug])
    res = client.get(aide_url)
    # THEN get a 200, and get a link to the parent page
    assert res.status_code == 200
    html = res.content.decode("utf-8")
    assert (
        f'href="{reverse("aides:parent-aide", args=[aide.parent.pk, aide.parent.slug])}"'
        in html
    )
    # WHEN calling the parent's public URL
    res = client.get(
        reverse("aides:parent-aide", args=[aide.parent.pk, aide.parent.slug]),
        headers={"referer": aide_url},
    )
    assert res.status_code == 200
    html = res.content.decode("utf-8")
    assert f'class="fr-breadcrumb__link" href="{aide_url}?"' in html


@pytest.mark.django_db
@pytest.mark.parametrize("aide__status", [Aide.Status.REVIEW_EXPERT])
def test_sneak_peek_view(client, aide):
    # GIVEN a non-published Aide which requires external validation
    assert not aide.is_published
    assert aide.status == Aide.Status.REVIEW_EXPERT

    # WHEN calling its sneak-peek view
    aide_sneak_peek_url = reverse(
        "aides:aide-sneak-peek", args=[aide.pk, aide.sneak_peek_token]
    )
    res = client.get(aide_sneak_peek_url)

    # THEN get a 200
    assert res.status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize("aide__status", [Aide.Status.REVIEW_EXPERT])
def test_sneak_peek_view_returns_404_if_wrong_token(client, aide):
    # GIVEN a non-published Aide which requires external validation
    assert not aide.is_published
    assert aide.status == Aide.Status.REVIEW_EXPERT

    # WHEN calling its sneak-peek view
    aide_sneak_peek_url = reverse(
        "aides:aide-sneak-peek", args=[aide.pk, "wrong_token"]
    )
    res = client.get(aide_sneak_peek_url)

    # THEN get a 404
    assert res.status_code == 404


@pytest.mark.django_db
def test_aide_detail_dynamic_breadcrumb(client, aide_published):
    # GIVEN a published Aide and an anonymous client
    aide = aide_published
    assert aide.is_published
    # WHEN calling its public URL with legitimate querystring for dynamic breadcrumb
    res = client.get(
        reverse(
            "aides:aide",
            args=[aide.pk, aide.slug],
            query={
                "breadcrumb_entry_point_title": "Vos résultats",
                "breadcrumb_entry_point_url": "/example_results_page",
                "breadcrumb_first_aide_title": "La première aide consultée",
                "breadcrumb_first_aide_url": "/aide/example_aide",
            },
        )
    )
    # THEN get a 200
    # and the dynamic breadcrumb DOES NOT display malicious link
    assert res.status_code == 200
    assert 'href="/example_results_page"' in res.content.decode("utf-8")
    assert 'href="/aide/example_aide"' in res.content.decode("utf-8")


@pytest.mark.django_db
def test_aide_detail_avoid_dynamic_breadcrumb_vulnerability_entry_point_url(
    client, aide_published
):
    # GIVEN a published Aide and an anonymous client
    aide = aide_published
    assert aide.is_published
    # WHEN calling its public URL with malicious querystring for dynamic breadcrumb
    res = client.get(
        reverse(
            "aides:aide",
            args=[aide.pk, aide.slug],
            query={
                "breadcrumb_entry_point_title": "Super promo",
                "breadcrumb_entry_point_url": "http://malicious.com",
            },
        )
    )
    # THEN get a 200
    # and the dynamic breadcrumb DOES NOT display malicious link
    assert res.status_code == 200
    assert 'href="http://malicious.com"' not in res.content.decode("utf-8")


@pytest.mark.django_db
def test_aide_detail_avoid_dynamic_breadcrumb_vulnerability_first_aide_url(
    client, aide_published
):
    # GIVEN a published Aide and an anonymous client
    aide = aide_published
    assert aide.is_published
    # WHEN calling its public URL with malicious querystring for dynamic breadcrumb
    res = client.get(
        reverse(
            "aides:aide",
            args=[aide.pk, aide.slug],
            query={
                "breadcrumb_first_aide_title": "Super promo",
                "breadcrumb_first_aide_url": "http://malicious.com",
            },
        )
    )
    # THEN get a 200
    # and the dynamic breadcrumb DOES NOT display malicious link
    assert res.status_code == 200
    assert 'href="http://malicious.com"' not in res.content.decode("utf-8")
