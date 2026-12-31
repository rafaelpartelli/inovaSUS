from django.urls import path

from . import views

urlpatterns = [
    path("farmacia/", views.dispensacao, name="farm_dispensacao"),
    path("farmacia/entregar/<int:pk>/", views.entregar, name="farm_entregar"),
    path("farmacia/prescrever/<int:pk>/", views.prescrever, name="farm_prescrever"),
    path("farmacia/cancelar/<int:pk>/", views.cancelar, name="farm_cancelar"),
    path("farmacia/pedir/", views.pedir, name="farm_pedir"),
    path("farmacia/caf/", views.caf, name="farm_caf"),
    path("farmacia/caf/pedido/<int:pk>/", views.atender_pedido, name="farm_atender_pedido"),
]
