from django.urls import path

from . import views

urlpatterns = [
    path("gestao/capacidade/<int:pk>/", views.capacidade, name="gestao_capacidade"),
    path("gestao/<str:area>/", views.painel, name="gestao_painel"),
    path("estoque/", views.estoque, name="estoque"),
]
