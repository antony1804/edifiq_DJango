from django import forms
from apps.core.formularios.validacion import ValidatedForm
from apps.core.models import TipoDocumento
from apps.personas.models import Persona
from apps.core.formularios.base import StyledForm
from apps.core.seguridad.validaciones_contrasena import AYUDA_CONTRASENA
from apps.core.validaciones_documento import mensaje_validacion_documento


class PerfilForm(StyledForm):
    """Obsoleto: la aplicación usa la tabla original `usuario` (sin Perfil)."""
    pass


class PerfilCuentaForm(ValidatedForm):
    tipo_documento = forms.ModelChoiceField(
        queryset=TipoDocumento.objects.all(),
        label='Tipo de documento',
        widget=forms.Select(attrs={'class': 'field-input'}),
    )
    numero_documento = forms.CharField(
        label='Número de documento',
        max_length=20,
        widget=forms.TextInput(attrs={'class': 'field-input', 'inputmode': 'numeric'}),
    )
    nombres = forms.CharField(
        label='Nombres',
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'field-input'}),
    )
    apellidos = forms.CharField(
        label='Apellidos',
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'field-input'}),
    )
    telefono = forms.CharField(
        label='Teléfono',
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'field-input', 'inputmode': 'tel'}),
    )
    correo = forms.EmailField(
        label='Correo electrónico',
        max_length=100,
        required=False,
        widget=forms.EmailInput(attrs={'class': 'field-input', 'autocomplete': 'email'}),
    )
    current_password = forms.CharField(
        label='Contraseña actual',
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'autocomplete': 'current-password',
        }),
    )
    new_password = forms.CharField(
        label='Nueva contraseña',
        required=False,
        help_text=AYUDA_CONTRASENA,
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'autocomplete': 'new-password',
            'minlength': '8',
        }),
    )
    confirm_new_password = forms.CharField(
        label='Confirmar nueva contraseña',
        required=False,
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'autocomplete': 'new-password',
            'minlength': '8',
        }),
    )

    def __init__(
        self,
        *args,
        usuario,
        force_password_change=False,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        self.persona = usuario.persona
        self.force_password_change = force_password_change
        self.fields['tipo_documento'].queryset = TipoDocumento.objects.all().order_by('id_tipo_documento')
        self.initial.update({
            'tipo_documento': self.persona.tipo_documento_id,
            'numero_documento': self.persona.numero_documento,
            'nombres': self.persona.nombres,
            'apellidos': self.persona.apellidos,
            'telefono': self.persona.telefono or '',
            'correo': self.persona.correo or '',
        })

    def clean_numero_documento(self):
        value = (self.cleaned_data.get('numero_documento') or '').strip()
        error = mensaje_validacion_documento(
            self.cleaned_data.get('tipo_documento'),
            value,
        )
        if error:
            raise forms.ValidationError(error)
        return value

    def clean_nombres(self):
        return (self.cleaned_data.get('nombres') or '').strip()

    def clean_apellidos(self):
        return (self.cleaned_data.get('apellidos') or '').strip()

    def clean_telefono(self):
        import re

        value = (self.cleaned_data.get('telefono') or '').strip()
        if value and not re.fullmatch(r'\d{10}', value):
            raise forms.ValidationError('El teléfono debe tener exactamente 10 dígitos numéricos.')
        return value or None

    def clean_correo(self):
        return (self.cleaned_data.get('correo') or '').strip().lower() or None

    def clean_current_password(self):
        from apps.core.seguridad.autenticacion_esquema import check_schema_password

        password = self.cleaned_data.get('current_password') or ''
        if not check_schema_password(password, self.usuario.password):
            raise forms.ValidationError('La contraseña actual no es correcta.')
        return password

    def clean(self):
        data = super().clean()
        tipo_documento = data.get('tipo_documento')
        numero_documento = data.get('numero_documento')
        if tipo_documento and numero_documento:
            duplicate = Persona.objects.filter(
                tipo_documento=tipo_documento,
                numero_documento=numero_documento,
            ).exclude(pk=self.persona.pk).exists()
            if duplicate:
                self.add_error('numero_documento', 'Ya existe una persona con ese tipo y número de documento.')

        new_password = data.get('new_password') or ''
        confirm_new_password = data.get('confirm_new_password') or ''
        if self.force_password_change and not new_password and not confirm_new_password:
            self.add_error(
                'new_password',
                'Debes establecer una contraseña nueva para continuar.',
            )
        if new_password or confirm_new_password:
            if not new_password:
                self.add_error('new_password', 'Ingresa la nueva contraseña.')
            elif new_password != confirm_new_password:
                self.add_error('confirm_new_password', 'Las contraseñas no coinciden.')
            else:
                from django.contrib.auth.password_validation import validate_password

                try:
                    validate_password(new_password)
                except forms.ValidationError as error:
                    self.add_error('new_password', error)
        return data

    def save(self):
        from apps.core.seguridad.autenticacion_esquema import set_schema_password

        for field in ('tipo_documento', 'numero_documento', 'nombres', 'apellidos', 'telefono', 'correo'):
            setattr(self.persona, field, self.cleaned_data[field])
        self.persona.save(update_fields=[
            'tipo_documento',
            'numero_documento',
            'nombres',
            'apellidos',
            'telefono',
            'correo',
            'fecha_actualizacion',
        ])

        new_password = self.cleaned_data.get('new_password')
        if new_password:
            self.usuario.password = set_schema_password(new_password)
            self.usuario.save(update_fields=['password', 'fecha_actualizacion'])
        return self.persona
