from django.urls import path

from . import views

urlpatterns = [
    path("", views.consulta, name="agente"),
    path("adjuntar/", views.adjuntar, name="agente_adjuntar"),
    path("preguntar/", views.preguntar, name="agente_preguntar"),
    path("revisar/", views.revisar, name="agente_revisar"),
    path("analisis/<int:pk>/", views.analisis_estado, name="agente_analisis"),
    path(
        "analisis/<int:pk>/cancelar/",
        views.analisis_cancelar,
        name="agente_analisis_cancelar",
    ),
    path("fragmento/<int:pk>/", views.fragmento, name="agente_fragmento"),
    path("conversaciones/<int:pk>/", views.conversacion, name="agente_conversacion"),
    path(
        "conversaciones/<int:pk>/renombrar/",
        views.conversacion_renombrar,
        name="agente_conversacion_renombrar",
    ),
    path(
        "conversaciones/<int:pk>/borrar/",
        views.conversacion_borrar,
        name="agente_conversacion_borrar",
    ),
    path("criterios/", views.criterios, name="agente_criterios"),
    path("criterios/compuesto/nuevo/", views.compuesto_nuevo, name="agente_compuesto"),
    path("reglas/", views.reglas, name="agente_reglas"),
    path(
        "reglas/<int:pk>/desactivar/",
        views.regla_desactivar,
        name="agente_regla_desactivar",
    ),
    path("registro/", views.registro, name="agente_registro"),
    path("biblioteca/", views.biblioteca, name="agente_biblioteca"),
    path("biblioteca/subir/", views.subir, name="agente_subir"),
    path("biblioteca/<int:pk>/estado/", views.estado, name="agente_estado"),
]
