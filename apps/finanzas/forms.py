from django import forms
from apps.usuarios.models import Categoria, Gasto, Ingreso


class IngresoForm(forms.ModelForm):
    fecha = forms.DateField(
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"class": "form-control", "type": "date"},
        ),
        error_messages={"invalid": "Selecciona una fecha válida."},
    )

    class Meta:
        model = Ingreso
        fields = ["descripcion", "cantidad", "fecha", "categoria"]
        widgets = {
            "descripcion": forms.TextInput(
                attrs={"class": "form-control", "maxlength": 100, "placeholder": "Ej. Nómina mensual"}
            ),
            "cantidad": forms.NumberInput(
                attrs={"class": "form-control", "min": "0.01", "step": "0.01", "placeholder": "0.00"}
            ),
            "categoria": forms.Select(attrs={"class": "form-select"}),
        }
        error_messages = {
            "descripcion": {"required": "La descripción es obligatoria."},
            "cantidad": {"required": "La cantidad es obligatoria."},
            "fecha": {"required": "La fecha es obligatoria."},
            "categoria": {"required": "Selecciona una categoría."},
        }

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        self.fields["categoria"].queryset = Categoria.objects.filter(
            usuario=usuario,
            tipo=Categoria.Tipo.INGRESO,
        )
        self.fields["categoria"].empty_label = "Selecciona una categoría"

    def save(self, commit=True):
        ingreso = super().save(commit=False)
        ingreso.usuario = self.usuario
        if commit:
            ingreso.save()
        return ingreso


class GastoForm(forms.ModelForm):
    fecha = forms.DateField(
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"class": "form-control", "type": "date"},
        ),
        error_messages={"invalid": "Selecciona una fecha válida."},
    )

    class Meta:
        model = Gasto
        fields = ["descripcion", "cantidad", "fecha", "categoria"]
        widgets = {
            "descripcion": forms.TextInput(
                attrs={"class": "form-control", "maxlength": 100, "placeholder": "Ej. Compra de despensa"}
            ),
            "cantidad": forms.NumberInput(
                attrs={"class": "form-control", "min": "0.01", "step": "0.01", "placeholder": "0.00"}
            ),
            "categoria": forms.Select(attrs={"class": "form-select"}),
        }
        error_messages = {
            "descripcion": {"required": "La descripción es obligatoria."},
            "cantidad": {"required": "La cantidad es obligatoria."},
            "fecha": {"required": "La fecha es obligatoria."},
            "categoria": {"required": "Selecciona una categoría."},
        }

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        self.fields["categoria"].queryset = Categoria.objects.filter(
            usuario=usuario,
            tipo=Categoria.Tipo.GASTO,
        )
        self.fields["categoria"].empty_label = "Selecciona una categoría"

    def save(self, commit=True):
        gasto = super().save(commit=False)
        gasto.usuario = self.usuario
        if commit:
            gasto.save()
        return gasto


class CategoriaForm(forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ["nombre", "tipo"]
        widgets = {
            "nombre": forms.TextInput(
                attrs={"class": "form-control", "maxlength": 40, "placeholder": "Ej. Transporte"}
            ),
            "tipo": forms.Select(attrs={"class": "form-select"}),
        }
        error_messages = {"nombre": {"required": "Escribe el nombre de la categoría."}}

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        if self.instance.pk and (
            self.instance.ingresos.exists() or self.instance.gastos.exists()
        ):
            self.fields["tipo"].disabled = True
            self.fields["tipo"].help_text = (
                "El tipo no se puede cambiar porque esta categoría ya tiene movimientos asociados."
            )

    def clean_nombre(self):
        return self.cleaned_data["nombre"].strip()

    def clean(self):
        cleaned_data = super().clean()
        nombre = cleaned_data.get("nombre")
        tipo = cleaned_data.get("tipo")
        if not nombre or not tipo:
            return cleaned_data

        duplicada = Categoria.objects.filter(
            usuario=self.usuario,
            tipo=tipo,
            nombre__iexact=nombre,
        )
        if self.instance.pk:
            duplicada = duplicada.exclude(pk=self.instance.pk)
        if duplicada.exists():
            self.add_error("nombre", "Ya existe una categoría con ese nombre y tipo en tu cuenta.")
        return cleaned_data

    def save(self, commit=True):
        categoria = super().save(commit=False)
        categoria.usuario = self.usuario
        if commit:
            categoria.save()
        return categoria
