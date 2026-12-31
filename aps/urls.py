from django.urls import path

from . import views

urlpatterns = [
    path("atendimentos/", views.lista, name="aps_lista"),
    path("atendimentos/adicionar/", views.adicionar, name="aps_adicionar"),
    path("atendimentos/<int:pk>/retirar/<str:motivo>/", views.retirar, name="aps_retirar"),
    path("atendimentos/<int:pk>/escuta/", views.escuta, name="aps_escuta"),
    path("atendimentos/<int:pk>/atender/", views.atender, name="aps_atender"),
    path("atendimentos/<int:pk>/consumo/", views.consumo_alimentar, name="aps_consumo"),
    path("atendimentos/<int:pk>/anexar/", views.anexar, name="aps_anexar"),
    path("anexo/<int:pk>/", views.anexo, name="aps_anexo"),
    path("codigos/", views.buscar_codigos, name="aps_codigos"),
    path("agenda/", views.agenda, name="aps_agenda"),
    path("agenda/novo/<int:pessoa_pk>/", views.agendar, name="aps_agendar"),
    path("agenda/<int:pk>/<str:acao>/", views.marcar, name="aps_marcar"),
    path("cidadao/<int:pk>/vacinas/", views.cartao_vacina, name="aps_vacinas"),
    path("cidadao/<int:pk>/odontograma/", views.odontograma, name="aps_odontograma"),
    path("vacina/<int:pk>/anular/", views.anular_vacina, name="aps_vacina_anular"),
    path("cidadao/<int:pk>/prontuario/", views.prontuario, name="aps_prontuario"),
    path("registro/<int:pk>/adendo/", views.adendo, name="aps_adendo"),
]
