from django.urls import path

from . import views

urlpatterns = [
    path("documentos/cidadao/<int:pk>/", views.lista, name="doc_lista"),
    path("documentos/cidadao/<int:pk>/<slug:tipo>/", views.novo, name="doc_novo"),
    path("documentos/<int:pk>/", views.imprimir, name="doc_imprimir"),
    path("documentos/<int:pk>/cancelar/", views.cancelar, name="doc_cancelar"),
]
