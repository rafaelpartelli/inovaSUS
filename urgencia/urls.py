from django.urls import path

from . import views

urlpatterns = [
    path("urgencia/", views.painel, name="urg_painel"),
    path("urgencia/chegada/", views.chegada, name="urg_chegada"),
    path("urgencia/<int:pk>/classificar/", views.classificar, name="urg_classificar"),
    path("urgencia/<int:pk>/atender/", views.atender, name="urg_atender"),
    path("internacao/", views.internacoes, name="urg_internacoes"),
    path("internacao/nova/<int:pessoa_pk>/", views.internar, name="urg_internar"),
    path("internacao/<int:pk>/", views.internacao, name="urg_internacao"),
    path("leitos/", views.leitos, name="urg_leitos"),
    path("pos-alta/", views.pos_alta, name="urg_posalta"),
    path("pos-alta/<str:tipo>/<int:pk>/", views.contato, name="urg_contato"),
]
