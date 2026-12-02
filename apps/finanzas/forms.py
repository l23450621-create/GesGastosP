from django import forms
from apps.usuarios.models import Categoria, Ingreso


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
