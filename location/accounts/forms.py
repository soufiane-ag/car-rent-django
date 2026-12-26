from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.core.exceptions import ValidationError

from vehicules.forms import validate_and_process_image
from .models import Utilisateur


class UserRegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=30, required=True, label='Prénom')
    last_name = forms.CharField(max_length=30, required=True, label='Nom')

    class Meta:
        model = Utilisateur
        fields = ['username', 'first_name', 'last_name', 'email', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'
            field.help_text = ''

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if email and Utilisateur.objects.filter(email__iexact=email).exists():
            raise ValidationError("Cette adresse email est déjà utilisée.")
        return email


class UserLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'


class ProfileUpdateForm(forms.ModelForm):
    first_name = forms.CharField(max_length=30, required=True, label='Prénom')
    last_name = forms.CharField(max_length=30, required=True, label='Nom')
    email = forms.EmailField(required=True, label='Adresse email')

    class Meta:
        model = Utilisateur
        fields = [
            'first_name',
            'last_name',
            'email',
            'telephone',
            'adresse',
            'ville',
            'code_postal',
            'pays',
            'date_naissance',
            'numero_permis',
            'date_validite_permis',
            'photo_permis',
        ]

        labels = {
            'photo_permis': 'Photo du permis de conduire (JPG / PNG / WEBP)',
        }

        widgets = {
            'date_naissance': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'date_validite_permis': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'photo_permis': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
        }

    def clean_photo_permis(self):
        photo = self.cleaned_data.get('photo_permis')
        if photo and hasattr(photo, 'content_type'):
            return validate_and_process_image(photo, prefix='permis', max_size=(1400, 1000))
        return photo

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        qs = Utilisateur.objects.filter(email__iexact=email)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if email and qs.exists():
            raise ValidationError("Cette adresse email est déjà utilisée par un autre compte.")
        return email


class AdminAddUserForm(forms.ModelForm):
    password1 = forms.CharField(
        label='Mot de passe',
        widget=forms.PasswordInput(attrs={
            'class': 'admin-input',
            'placeholder': 'Mot de passe'
        })
    )

    password2 = forms.CharField(
        label='Confirmer le mot de passe',
        widget=forms.PasswordInput(attrs={
            'class': 'admin-input',
            'placeholder': 'Confirmer le mot de passe'
        })
    )

    role = forms.ChoiceField(
        label='Rôle',
        choices=[
            ('client', 'Client'),
            ('admin', 'Administrateur'),
        ],
        widget=forms.Select(attrs={
            'class': 'admin-input'
        })
    )

    class Meta:
        model = Utilisateur
        fields = [
            'username',
            'first_name',
            'last_name',
            'email',
            'telephone',
            'adresse',
            'ville',
            'numero_permis',
            'date_validite_permis',
        ]

        labels = {
            'username': "Nom d'utilisateur",
            'first_name': 'Prénom',
            'last_name': 'Nom',
            'email': 'Email',
            'telephone': 'Téléphone',
            'adresse': 'Adresse',
            'ville': 'Ville',
            'numero_permis': 'Numéro de permis',
            'date_validite_permis': 'Date validité permis',
        }

        widgets = {
            'username': forms.TextInput(attrs={
                'class': 'admin-input',
                'placeholder': "Nom d'utilisateur"
            }),
            'first_name': forms.TextInput(attrs={
                'class': 'admin-input',
                'placeholder': 'Prénom'
            }),
            'last_name': forms.TextInput(attrs={
                'class': 'admin-input',
                'placeholder': 'Nom'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'admin-input',
                'placeholder': 'Email'
            }),
            'telephone': forms.TextInput(attrs={
                'class': 'admin-input',
                'placeholder': 'Téléphone'
            }),
            'adresse': forms.TextInput(attrs={
                'class': 'admin-input',
                'placeholder': 'Adresse'
            }),
            'ville': forms.TextInput(attrs={
                'class': 'admin-input',
                'placeholder': 'Ville'
            }),
            'numero_permis': forms.TextInput(attrs={
                'class': 'admin-input',
                'placeholder': 'Numéro de permis'
            }),
            'date_validite_permis': forms.DateInput(attrs={
                'type': 'date',
                'class': 'admin-input'
            }),
        }

    def clean_username(self):
        username = (self.cleaned_data.get('username') or '').strip()
        if Utilisateur.objects.filter(username__iexact=username).exists():
            raise ValidationError("Ce nom d'utilisateur existe déjà.")
        return username

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if email and Utilisateur.objects.filter(email__iexact=email).exists():
            raise ValidationError("Cet email existe déjà.")
        return email

    def clean_password1(self):
        password1 = self.cleaned_data.get('password1')
        if password1 and len(password1) < 8:
            raise ValidationError('Le mot de passe doit contenir au moins 8 caractères.')
        return password1

    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')

        if password1 and password2 and password1 != password2:
            raise ValidationError('Les deux mots de passe ne correspondent pas.')

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        password = self.cleaned_data.get('password1')
        role = self.cleaned_data.get('role')

        user.set_password(password)

        if role == 'admin':
            user.is_staff = True
            user.is_superuser = False
        else:
            user.is_staff = False
            user.is_superuser = False

        user.is_active = True

        if commit:
            user.save()

        return user
