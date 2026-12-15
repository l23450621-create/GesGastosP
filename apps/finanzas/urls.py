from django.urls import path

from . import views


urlpatterns = [
    path("dashboard/", views.dashboard, name="inicio"),
    path("ingresos/", views.lista_ingresos, name="ingresos"),
    path("ingresos/nuevo/", views.crear_ingreso, name="crear_ingreso"),
    path("ingresos/<int:pk>/consultar/", views.consultar_ingreso, name="consultar_ingreso"),
    path("ingresos/<int:pk>/editar/", views.editar_ingreso, name="editar_ingreso"),
    path("ingresos/<int:pk>/eliminar/", views.eliminar_ingreso, name="eliminar_ingreso"),
    path("gastos/", views.lista_gastos, name="gastos"),
    path("gastos/nuevo/", views.crear_gasto, name="crear_gasto"),
    path("gastos/<int:pk>/consultar/", views.consultar_gasto, name="consultar_gasto"),
    path("gastos/<int:pk>/editar/", views.editar_gasto, name="editar_gasto"),
    path("gastos/<int:pk>/eliminar/", views.eliminar_gasto, name="eliminar_gasto"),
    path("categorias/", views.lista_categorias, name="categorias"),
    path("categorias/nueva/", views.crear_categoria, name="crear_categoria"),
    path("categorias/<int:pk>/consultar/", views.consultar_categoria, name="consultar_categoria"),
    path("categorias/<int:pk>/editar/", views.editar_categoria, name="editar_categoria"),
    path("categorias/<int:pk>/eliminar/", views.eliminar_categoria, name="eliminar_categoria"),
    path("movimientos/", views.lista_movimientos, name="movimientos"),
    path("resumen-financiero/", views.resumen_financiero, name="resumen_financiero"),
    path("reportes/", views.reportes, name="reportes"),
]
