from django import forms

from .models import Sector


class SectorForm(forms.ModelForm):
    class Meta:
        model = Sector
        fields = ("name", "is_active")
        labels = {"name": "Nome do setor", "is_active": "Setor ativo"}
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
