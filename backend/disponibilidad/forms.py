from django import forms

from .models import Asignatura, CargaNoLectiva, Docente, Periodo


class CargaNoLectivaForm(forms.Form):
    tipo = forms.ChoiceField(choices=CargaNoLectiva.Tipo.choices)
    actividad = forms.CharField()
    horas = forms.DecimalField(min_value=0, max_digits=6, decimal_places=2)


class DatosDocenteForm(forms.Form):
    telefono = forms.CharField(label="Teléfono", max_length=30, required=False)
    correo = forms.EmailField(
        label="Correo electrónico", max_length=254, required=False,
        error_messages={"invalid": "Ingresa un correo electrónico válido."},
    )
    horas_dedicacion = forms.IntegerField(
        label="Horas de dedicación", min_value=0, max_value=9999, required=False,
        error_messages={
            "invalid": "Ingresa un número entero de horas.",
            "min_value": "Las horas no pueden ser negativas.",
            "max_value": "Ingresa hasta 9999 horas.",
        },
    )


class PeriodoPreparacionForm(forms.ModelForm):
    class Meta:
        model = Periodo
        fields = ("codigo", "denominacion")
        labels = {"codigo": "Código del periodo", "denominacion": "Nombre del periodo"}
        error_messages = {
            "codigo": {"unique": "Este código de periodo ya está registrado.", "required": "Ingresa el código del periodo.", "max_length": "Usa como máximo %(limit_value)s caracteres."},
            "denominacion": {"required": "Ingresa el nombre del periodo.", "max_length": "Usa como máximo %(limit_value)s caracteres."},
        }


class DocentePreparacionForm(forms.ModelForm):
    contacto = forms.CharField(label="Contacto", max_length=254, required=False, error_messages={"max_length": "Usa como máximo %(limit_value)s caracteres."})

    class Meta:
        model = Docente
        fields = ("codigo", "nombres", "contacto")
        labels = {"codigo": "Código docente", "nombres": "Apellidos y nombres"}
        error_messages = {
            "codigo": {"unique": "Este código docente ya está registrado.", "required": "Ingresa el código docente.", "max_length": "Usa como máximo %(limit_value)s caracteres."},
            "nombres": {"required": "Ingresa los apellidos y nombres.", "max_length": "Usa como máximo %(limit_value)s caracteres."},
        }


class AsignaturaPreparacionForm(forms.ModelForm):
    class Meta:
        model = Asignatura
        fields = ("codigo", "denominacion")
        labels = {"codigo": "Código de asignatura", "denominacion": "Nombre de asignatura"}
        error_messages = {
            "codigo": {"unique": "Este código de asignatura ya está registrado.", "required": "Ingresa el código de asignatura.", "max_length": "Usa como máximo %(limit_value)s caracteres."},
            "denominacion": {"required": "Ingresa el nombre de la asignatura.", "max_length": "Usa como máximo %(limit_value)s caracteres."},
        }
