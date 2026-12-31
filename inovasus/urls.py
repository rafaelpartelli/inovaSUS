from django.urls import include, path

from nucleo import views
from nucleo.api import api

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("entrar/", views.entrar, name="entrar"),
    path("sair/", views.sair, name="sair"),
    path("segundo-fator/", views.segundo_fator, name="segundo_fator"),
    path("segundo-fator/qr.svg", views.qr_code, name="qr_code"),
    path("senha/", views.alterar_senha, name="alterar_senha"),
    path("sobre/", views.sobre, name="sobre"),
    path("acesso/", views.escolher_acesso, name="escolher_acesso"),
    path("cidadaos/", views.pessoas, name="pessoas"),
    path("cidadaos/novo/", views.pessoa_editar, name="pessoa_nova"),
    path("cidadaos/<int:pk>/", views.pessoa, name="pessoa"),
    path("cidadaos/<int:pk>/editar/", views.pessoa_editar, name="pessoa_editar"),
    path("usuarios/", views.usuarios, name="usuarios"),
    path("usuarios/novo/", views.usuario_novo, name="usuario_novo"),
    path("usuarios/<int:pk>/encerrar/", views.encerrar_acesso, name="encerrar_acesso"),
    path("auditoria/", views.trilha, name="trilha"),
    path("api/v1/", api.urls),
    path("aps/", include("aps.urls")),
    path("", include("urgencia.urls")),
    path("", include("gestao.urls")),
    path("", include("farmacia.urls")),
    path("", include("documentos.urls")),
    path("", include("integracoes.urls")),
]
for nome, rota in {
    "estabelecimento": "estabelecimentos",
    "equipe": "equipes",
    "profissional": "profissionais",
    "lotacao": "lotacoes",
    "microarea": "microareas",
    "domicilio": "domicilios",
}.items():
    urlpatterns += [
        path(f"{rota}/", views.lista, {"nome": nome}, name=nome),
        path(f"{rota}/novo/", views.editar, {"nome": nome}, name=f"{nome}_novo"),
        path(f"{rota}/<int:pk>/", views.editar, {"nome": nome}, name=f"{nome}_editar"),
    ]
