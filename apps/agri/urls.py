from django.views.generic import TemplateView
from django.urls import path

from .views import (
    AboutView,
    SitemapView,
    HomeView,
    ResultsView,
    CreateAlerteView,
    ListAlertesView,
)


app_name = "agri"
urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("pages/plan-du-site", SitemapView.as_view(), name="sitemap"),
    path("pages/a-propos", AboutView.as_view(), name="about"),
    path("aides", ResultsView.as_view(), name="results"),
    path(
        "aides-less",
        TemplateView.as_view(template_name="agri/_partials/results_less.html"),
        name="results-less",
    ),
    path("creer-une-alerte", CreateAlerteView.as_view(), name="alerte-create"),
    path(
        "gerer-mes-alertes/<str:token>", ListAlertesView.as_view(), name="alerte-list"
    ),
]
