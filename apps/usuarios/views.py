from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import (
    FormularioCambioContrasena,
    FormularioInicioSesion,
    FormularioPerfil,
    FormularioRegistro,
)


def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    form = FormularioInicioSesion(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = authenticate(
            request,
            username=form.cleaned_data["identificador"].strip(),
            password=form.cleaned_data["contrasena"],
        )
        if usuario is None:
            form.add_error(None, "Los datos de acceso no son válidos.")
        else:
            login(request, usuario)
            siguiente = request.POST.get("next", "")
            if not url_has_allowed_host_and_scheme(
                siguiente,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                siguiente = ""
            return redirect(siguiente or "inicio")

    return render(
        request,
        "usuarios/iniciar_sesion.html",
        {"form": form, "siguiente": request.GET.get("next", "")},
    )


def registrar_usuario(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    form = FormularioRegistro(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Tu cuenta quedó creada. Ya puedes iniciar sesión.")
        return redirect("iniciar_sesion")

    return render(request, "usuarios/registro.html", {"form": form})


@login_required
def inicio(request):
    return render(request, "usuarios/inicio.html")


@require_POST
def cerrar_sesion(request):
    logout(request)
    messages.success(request, "Has cerrado sesión correctamente.")
    return redirect("iniciar_sesion")


@login_required
def perfil(request):
    usuario = request.user
    perfil_form = FormularioPerfil(instance=usuario)
    contrasena_form = FormularioCambioContrasena(user=usuario)
    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "perfil":
            perfil_form = FormularioPerfil(request.POST, instance=usuario)
            if perfil_form.is_valid():
                perfil_form.save()
                messages.success(request, "Tus datos de perfil se actualizaron correctamente.")
                return redirect("perfil")
        elif accion == "contrasena":
            contrasena_form = FormularioCambioContrasena(usuario, request.POST)
            if contrasena_form.is_valid():
                contrasena_form.save()
                update_session_auth_hash(request, usuario)
                messages.success(request, "Tu contraseña se cambió correctamente.")
                return redirect("perfil")
    return render(request, "usuarios/perfil.html", {
        "perfil_form": perfil_form,
        "contrasena_form": contrasena_form,
    })
