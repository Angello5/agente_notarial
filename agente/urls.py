from django.urls import path

from . import views

urlpatterns = [
    path("", views.consulta, name="agente"),
    path("adjuntar/", views.adjuntar, name="agente_adjuntar"),
    path("preguntar/", views.preguntar, name="agente_preguntar"),
    path("fragmento/<int:pk>/", views.fragmento, name="agente_fragmento"),
    path("biblioteca/", views.biblioteca, name="agente_biblioteca"),
    path("biblioteca/subir/", views.subir, name="agente_subir"),
    path("biblioteca/<int:pk>/estado/", views.estado, name="agente_estado"),
]
