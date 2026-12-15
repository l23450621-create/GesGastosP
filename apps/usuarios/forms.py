from django import forms
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Categoria, Usuario


class FormularioInicioSesion(forms.Form):
    identificador = forms.CharField(
        label="Usuario o correo electrónico",
        max_length=254,
        widget=forms.TextInput(attrs={"placeholder": "Tu usuario o correo", "autocomplete": "username"}),
    )
    contrasena = forms.CharField(
        label="Contraseña",
        min_length=8,
        widget=forms.PasswordInput(attrs={"placeholder": "Mínimo 8 caracteres", "autocomplete": "current-password"}),
    )


class FormularioRegistro(forms.Form):
    nombre_completo = forms.CharField(
        label="Nombre completo", max_length=60,
        validators=Usuario._meta.get_field("nombre_completo").validators,
        widget=forms.TextInput(attrs={"placeholder": "Ana García", "autocomplete": "name"}),
    )
    usuario = forms.CharField(
        label="Usuario", max_length=30,
        validators=Usuario._meta.get_field("username").validators,
        widget=forms.TextInput(attrs={"placeholder": "anagarcia", "autocomplete": "username"}),
    )
    correo = forms.EmailField(
        label="Correo electrónico",
        widget=forms.EmailInput(attrs={"placeholder": "nombre@correo.com", "autocomplete": "email"}),
    )
    contrasena = forms.CharField(
        label="Contraseña", min_length=8,
        help_text="Mínimo 8 caracteres, con mayúscula, número y carácter especial.",
        widget=forms.PasswordInput(attrs={"placeholder": "Mínimo 8 caracteres", "autocomplete": "new-password"}),
    )

    def clean_nombre_completo(self):
        return " ".join(self.cleaned_data["nombre_completo"].split())

    def clean_usuario(self):
        usuario = self.cleaned_data["usuario"].strip()
        if Usuario.objects.filter(username__iexact=usuario).exists():
            raise ValidationError("Ese nombre de usuario ya está registrado.")
        return usuario

    def clean_correo(self):
        correo = self.cleaned_data["correo"].strip().lower()
        if Usuario.objects.filter(email__iexact=correo).exists():
            raise ValidationError("Ese correo electrónico ya está registrado.")
        return correo

    def clean(self):
        cleaned_data = super().clean()
        contrasena = cleaned_data.get("contrasena")
        if contrasena:
            usuario = Usuario(
                username=cleaned_data.get("usuario", ""),
                email=cleaned_data.get("correo", ""),
                nombre_completo=cleaned_data.get("nombre_completo", ""),
            )
            try:
                validate_password(contrasena, user=usuario)
            except ValidationError as error:
                self.add_error("contrasena", error)
        return cleaned_data

    def save(self):
        if not self.is_valid():
            raise ValueError("No se puede registrar un usuario con datos inválidos.")
        categorias_iniciales = [
            ("Alimentación", Categoria.Tipo.GASTO), ("Transporte", Categoria.Tipo.GASTO),
            ("Entretenimiento", Categoria.Tipo.GASTO), ("Servicios", Categoria.Tipo.GASTO),
            ("Otros", Categoria.Tipo.GASTO), ("Salario", Categoria.Tipo.INGRESO),
            ("Ventas", Categoria.Tipo.INGRESO), ("Otros", Categoria.Tipo.INGRESO),
        ]
        with transaction.atomic():
            usuario = Usuario.objects.create_user(
                email=self.cleaned_data["correo"], username=self.cleaned_data["usuario"],
                nombre_completo=self.cleaned_data["nombre_completo"], password=self.cleaned_data["contrasena"],
            )
            Categoria.objects.bulk_create([
                Categoria(usuario=usuario, nombre=nombre, tipo=tipo)
                for nombre, tipo in categorias_iniciales
            ])
        return usuario


class FormularioPerfil(forms.ModelForm):
    class Meta:
        model = Usuario
        fields = ["nombre_completo", "username", "email"]
        labels = {
            "nombre_completo": "Nombre completo", "username": "Nombre de usuario",
            "email": "Correo electrónico",
        }
        widgets = {
            "nombre_completo": forms.TextInput(attrs={"class": "form-control", "autocomplete": "name"}),
            "username": forms.TextInput(attrs={"class": "form-control", "autocomplete": "username"}),
            "email": forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email"}),
        }

    def clean_nombre_completo(self):
        return " ".join(self.cleaned_data["nombre_completo"].split())

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if Usuario.objects.filter(username__iexact=username).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Ese nombre de usuario ya está registrado.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Usuario.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Ese correo electrónico ya está registrado.")
        return email

class FormularioCambioContrasena(PasswordChangeForm):
    error_messages = {
        **PasswordChangeForm.error_messages,
        "password_incorrect": "La contraseña actual no es correcta.",
        "password_mismatch": "Las contraseñas nuevas no coinciden.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Contraseña actual"
        self.fields["new_password1"].label = "Nueva contraseña"
        self.fields["new_password2"].label = "Confirma la nueva contraseña"
        self.fields["new_password1"].help_text = ""
        self.fields["new_password2"].help_text = ""
        self.fields["old_password"].widget.attrs.update({"class": "form-control", "autocomplete": "current-password"})
        self.fields["new_password1"].widget.attrs.update({"class": "form-control", "autocomplete": "new-password"})
        self.fields["new_password2"].widget.attrs.update({"class": "form-control", "autocomplete": "new-password"})
