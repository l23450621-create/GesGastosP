from django.contrib import admin
from django.urls import include, path

from apps.usuarios import views


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.iniciar_sesion, name="iniciar_sesion"),
    path("registro/", views.registrar_usuario, name="registrar_usuario"),
    path("perfil/", views.perfil, name="perfil"),
    path("cerrar-sesion/", views.cerrar_sesion, name="cerrar_sesion"),
    path("", include("apps.finanzas.urls")),
]
