from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class UsuarioCorreoBackend(ModelBackend):
    """Permite iniciar sesión con el nombre de usuario o el correo."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        identificador = username or kwargs.get("email")
        if not identificador or password is None:
            return None

        identificador = identificador.strip()
        campo = "email__iexact" if "@" in identificador else "username__iexact"
        modelo_usuario = get_user_model()
        try:
            usuario = modelo_usuario._default_manager.get(**{campo: identificador})
        except modelo_usuario.DoesNotExist:
            # Keep the response time similar when the account does not exist.
            modelo_usuario().set_password(password)
            return None

        if usuario.check_password(password) and self.user_can_authenticate(usuario):
            return usuario
        return None
