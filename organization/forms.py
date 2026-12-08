from django import forms

from .models import Sector


class SectorForm(forms.ModelForm):
    class Meta:
        model = Sector
        fields = ("name", "description", "is_active")
        labels = {
            "name": "Nome do setor",
            "description": "Descrição",
            "is_active": "Setor ativo",
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
