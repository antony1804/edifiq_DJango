from django import forms
from apps.core.formularios.validacion import ValidatedForm


class LoginForm(ValidatedForm):
    username = forms.CharField(
        label='Usuario',
        max_length=50,
        widget=forms.TextInput(attrs={
            'placeholder': 'Usuario',
            'autocomplete': 'username',
        }),
    )
    password = forms.CharField(
        label='Contraseña',
        max_length=128,
        strip=False,
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Contraseña',
            'autocomplete': 'current-password',
        }),
    )
