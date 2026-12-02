from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import FormularioInicioSesion, FormularioRegistro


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
