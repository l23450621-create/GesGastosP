from django.conf import settings
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from .validators import validar_nombre_alfabetico, validar_usuario_alfanumerico


class AdministradorUsuarios(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, username, nombre_completo, password=None, **extra_fields):
        if not email:
            raise ValueError("El correo electrónico es obligatorio.")
        usuario = self.model(
            email=self.normalize_email(email),
            username=username,
            nombre_completo=nombre_completo,
            **extra_fields,
        )
        usuario.full_clean(exclude=["password"])
        if password:
            validate_password(password, user=usuario)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, email, username, nombre_completo, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Un superusuario debe tener is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Un superusuario debe tener is_superuser=True.")
        return self.create_user(email, username, nombre_completo, password, **extra_fields)


class Usuario(AbstractUser):
    nombre_completo = models.CharField(
        max_length=60,
        validators=[validar_nombre_alfabetico],
    )
    username = models.CharField(
        max_length=30,
        unique=True,
        validators=[validar_usuario_alfanumerico],
        error_messages={"unique": "Ese nombre de usuario ya está registrado."},
    )
    email = models.EmailField(unique=True)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username", "nombre_completo"]
    objects = AdministradorUsuarios()

    def __str__(self):
        return self.nombre_completo or self.username


class Categoria(models.Model):
    class Tipo(models.TextChoices):
        INGRESO = "INGRESO", "Ingreso"
        GASTO = "GASTO", "Gasto"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="categorias",
    )
    nombre = models.CharField(max_length=40)
    tipo = models.CharField(max_length=10, choices=Tipo.choices)

    class Meta:
        ordering = ["tipo", "nombre"]
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "nombre", "tipo"],
                name="categoria_unica_por_usuario_y_tipo",
            ),
        ]
        verbose_name = "categoría"
        verbose_name_plural = "categorías"

    def __str__(self):
        return f"{self.nombre} ({self.get_tipo_display()})"


class Ingreso(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ingresos",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="ingresos",
    )
    cantidad = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )
    fecha = models.DateField()
    descripcion = models.CharField(max_length=100)

    class Meta:
        ordering = ["-fecha", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(cantidad__gt=0),
                name="ingreso_cantidad_mayor_a_cero",
            ),
        ]
        verbose_name = "ingreso"
        verbose_name_plural = "ingresos"

    def clean(self):
        super().clean()
        if self.categoria_id and self.usuario_id:
            categoria = self.categoria
            if categoria.usuario_id != self.usuario_id:
                raise ValidationError({"categoria": "Selecciona una categoría de tu cuenta."})
            if categoria.tipo != Categoria.Tipo.INGRESO:
                raise ValidationError({"categoria": "Selecciona una categoría de ingreso."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Ingreso {self.cantidad} - {self.fecha}"


class Gasto(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gastos",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="gastos",
    )
    cantidad = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )
    fecha = models.DateField()
    descripcion = models.CharField(max_length=100)

    class Meta:
        ordering = ["-fecha", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(cantidad__gt=0),
                name="gasto_cantidad_mayor_a_cero",
            ),
        ]
        verbose_name = "gasto"
        verbose_name_plural = "gastos"

    def clean(self):
        super().clean()
        if self.categoria_id and self.usuario_id:
            categoria = self.categoria
            if categoria.usuario_id != self.usuario_id:
                raise ValidationError({"categoria": "Selecciona una categoría de tu cuenta."})
            if categoria.tipo != Categoria.Tipo.GASTO:
                raise ValidationError({"categoria": "Selecciona una categoría de gasto."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Gasto {self.cantidad} - {self.fecha}"
