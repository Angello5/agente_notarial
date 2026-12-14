from django.contrib.auth.decorators import login_required
from django.urls import path
from django.views.generic import RedirectView

# La portada es el agente; este módulo del ERP no tiene otra pantalla.
urlpatterns = [
    path(
        "",
        login_required(RedirectView.as_view(pattern_name="agente")),
        name="home",
    )
]
