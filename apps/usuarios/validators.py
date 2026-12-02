from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


def validar_nombre_alfabetico(value):
    permitido = all(caracter.isalpha() or caracter in " -'’" for caracter in value)
    if not permitido or not any(caracter.isalpha() for caracter in value):
        raise ValidationError(
            _("Escribe un nombre con letras; se permiten espacios, guiones y apóstrofos."),
            code="nombre_no_alfabetico",
        )


def validar_usuario_alfanumerico(value):
    if not value.isalnum():
        raise ValidationError(
            _("El nombre de usuario solo puede contener letras y números."),
            code="usuario_no_alfanumerico",
        )


class RequiereMayuscula:
    def validate(self, password, user=None):
        if not any(caracter.isupper() for caracter in password):
            raise ValidationError(_("La contraseña debe incluir al menos una mayúscula."), code="sin_mayuscula")

    def get_help_text(self):
        return _("La contraseña debe incluir al menos una mayúscula.")


class RequiereNumero:
    def validate(self, password, user=None):
        if not any(caracter.isdigit() for caracter in password):
            raise ValidationError(_("La contraseña debe incluir al menos un número."), code="sin_numero")

    def get_help_text(self):
        return _("La contraseña debe incluir al menos un número.")


class RequiereCaracterEspecial:
    def validate(self, password, user=None):
        if not any(not caracter.isalnum() and not caracter.isspace() for caracter in password):
            raise ValidationError(
                _("La contraseña debe incluir al menos un carácter especial."),
                code="sin_caracter_especial",
            )

    def get_help_text(self):
        return _("La contraseña debe incluir al menos un carácter especial.")
