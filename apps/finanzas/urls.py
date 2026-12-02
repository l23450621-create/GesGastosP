from django.urls import path

from . import views


urlpatterns = [
    path("dashboard/", views.dashboard, name="inicio"),
    path("ingresos/", views.lista_ingresos, name="ingresos"),
    path("ingresos/nuevo/", views.crear_ingreso, name="crear_ingreso"),
    path("ingresos/<int:pk>/editar/", views.editar_ingreso, name="editar_ingreso"),
    path("ingresos/<int:pk>/eliminar/", views.eliminar_ingreso, name="eliminar_ingreso"),
]
