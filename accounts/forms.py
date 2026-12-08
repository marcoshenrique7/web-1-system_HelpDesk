from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from organization.models import Sector

from .models import UserProfile

User = get_user_model()


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label="E-mail ou nome de usuário",
        widget=forms.TextInput(
            attrs={"autofocus": True, "class": "form-control"}
        ),
    )
    password = forms.CharField(
        label="Senha",
        strip=False,
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
    )

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if "@" in username:
            email = username.lower()
            matching_username = User.objects.filter(
                email__iexact=email
            ).values_list("username", flat=True).first()
            return matching_username or email
        return username


class StyledPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class ProfileSetPasswordForm(SetPasswordForm):
    """Form to choose a new password while signed in, without the old password."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].label = "Nova senha"
        self.fields["new_password2"].label = "Confirme a nova senha"
        for field in self.fields.values():
            field.widget.attrs.update(
                {"class": "form-control", "autocomplete": "new-password"}
            )


class UserForm(forms.ModelForm):
    email = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(attrs={"class": "form-control"}),
    )
    sectors = forms.ModelMultipleChoiceField(
        label="Setores",
        queryset=Sector.objects.none(),
        required=True,
        error_messages={"required": "Selecione pelo menos um setor."},
        widget=forms.SelectMultiple(attrs={"class": "form-select", "size": 5}),
    )
    role = forms.ChoiceField(
        label="Tipo de acesso",
        choices=UserProfile.Role.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    password = forms.CharField(
        label="Senha",
        required=False,
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "autocomplete": "new-password"}
        ),
    )
    confirm_password = forms.CharField(
        label="Confirme a senha",
        required=False,
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "autocomplete": "new-password"}
        ),
    )

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "is_active")
        labels = {
            "first_name": "Nome",
            "last_name": "Sobrenome",
            "is_active": "Usuário ativo",
        }
        help_texts = {"is_active": "Desmarque para desativar a conta."}
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, actor=None, **kwargs):
        self.actor = actor
        super().__init__(*args, **kwargs)
        is_new_user = self.instance._state.adding
        self.fields["password"].required = is_new_user
        self.fields["confirm_password"].required = is_new_user
        current_profile = None
        if self.instance.pk:
            current_profile = UserProfile.objects.filter(user=self.instance).first()
        if self.instance.is_superuser or (
            self.instance.pk and self.instance.is_staff
        ):
            current_role = UserProfile.Role.ADMIN
        elif current_profile:
            current_role = current_profile.role
        else:
            current_role = UserProfile.Role.COMMON
        self.fields["role"].initial = current_role
        if actor is not None and not actor.is_superuser:
            self.fields["role"].choices = [
                (current_role, dict(UserProfile.Role.choices)[current_role])
            ]
            self.fields["role"].disabled = True

        existing_sector_ids = []
        if self.instance.pk:
            existing_sector_ids = list(
                UserProfile.objects.filter(user=self.instance).values_list(
                    "sectors__pk", flat=True
                )
            )
        self.fields["sectors"].queryset = Sector.objects.filter(
            Q(is_active=True) | Q(pk__in=existing_sector_ids)
        ).distinct()
        if existing_sector_ids:
            self.fields["sectors"].initial = existing_sector_ids

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if len(email) > 150:
            raise ValidationError("O e-mail deve ter no máximo 150 caracteres.")

        matching_users = User.objects.filter(
            Q(email__iexact=email) | Q(username__iexact=email)
        )
        if self.instance.pk:
            matching_users = matching_users.exclude(pk=self.instance.pk)
        if matching_users.exists():
            raise ValidationError("Já existe um usuário com este e-mail.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirmation = cleaned_data.get("confirm_password")
        role = cleaned_data.get("role")

        if password != confirmation and (password or confirmation):
            self.add_error("confirm_password", "As senhas informadas não coincidem.")
        elif password:
            candidate = self.instance
            candidate.email = cleaned_data.get("email", candidate.email)
            candidate.first_name = cleaned_data.get(
                "first_name", candidate.first_name
            )
            try:
                validate_password(password, candidate)
            except ValidationError as error:
                self.add_error("password", error)

        if self.instance.pk and self.instance.is_superuser:
            if role != "admin":
                self.add_error(
                    "role", "Não é possível remover o acesso de um superusuário."
                )
            if cleaned_data.get("is_active") is False:
                self.add_error(
                    "is_active", "Não é possível desativar um superusuário."
                )

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data["email"]
        user.is_staff = user.is_superuser

        password = self.cleaned_data.get("password")
        if password:
            user.set_password(password)

        if commit:
            with transaction.atomic():
                user.save()
                profile, _ = UserProfile.objects.get_or_create(user=user)
                profile.role = self.cleaned_data["role"]
                profile.save(update_fields=["role"])
                profile.sectors.set(self.cleaned_data["sectors"])
        return user


class AccountProfileForm(forms.ModelForm):
    image = forms.ImageField(
        label="Foto de perfil",
        required=False,
        widget=forms.ClearableFileInput(
            attrs={"class": "profile-photo-input", "accept": "image/*", "id": "profile-image-input"}
        ),
    )
    email = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(attrs={"class": "form-control"}),
    )

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")
        labels = {"first_name": "Nome", "last_name": "Sobrenome"}
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
        }

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if len(email) > 150:
            raise ValidationError("O e-mail deve ter no máximo 150 caracteres.")
        if User.objects.filter(
            Q(email__iexact=email) | Q(username__iexact=email)
        ).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Já existe um usuário com este e-mail.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data["email"]
        if commit:
            user.save()
            profile, _ = UserProfile.objects.get_or_create(user=user)
            image = self.cleaned_data.get("image")
            if image:
                profile.image = image
                profile.save(update_fields=["image"])
        return user
