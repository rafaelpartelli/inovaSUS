from django.urls import path

from . import views

urlpatterns = [
    path("entrar/govbr/", views.govbr_entrar, name="govbr_entrar"),
    path("entrar/govbr/retorno/", views.govbr_retorno, name="govbr_retorno"),
    path("cadsus/", views.cadsus, name="cadsus"),
    path("integracoes/", views.integracoes, name="integracoes"),
    path("configuracao/", views.configuracao, name="configuracao"),
    path("configuracao/cnes/", views.cnes_importar, name="cnes_importar"),
    path("relatorios/", views.relatorios, name="relatorios"),
    path("assistente/", views.assistente, name="assistente"),
]
