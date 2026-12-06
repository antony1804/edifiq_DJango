from django import forms
from django.utils import timezone
from apps.core.models import EstadoUsuario, Rol, Usuario
from apps.personas.models import Persona
from apps.core.formularios.base import StyledForm
from apps.core.seguridad.validaciones_contrasena import AYUDA_CONTRASENA


class UsuarioForm(StyledForm):
    """Alta y edición de cuentas usando la tabla original `usuario` (sin auth_user/Perfil)."""
    password1 = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'autocomplete': 'new-password',
            'minlength': '8',
        }),
        required=False,
        help_text=AYUDA_CONTRASENA,
    )
    password2 = forms.CharField(
        label='Confirmar contraseña',
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'autocomplete': 'new-password',
            'minlength': '8',
        }),
        required=False,
    )

    class Meta:
        model = Usuario
        fields = ['username', 'estado_usuario', 'persona', 'rol']

    def __init__(self, *args, rol_actual=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.rol_actual = rol_actual
        if 'persona' in self.fields:
            used = Usuario.objects.exclude(pk=getattr(self.instance, 'pk', None)).values_list('persona_id', flat=True)
            qs = Persona.objects.filter(activo=True).exclude(pk__in=used).select_related(
                'tipo_documento'
            ).order_by('apellidos', 'nombres')
            if self.instance and getattr(self.instance, 'persona_id', None):
                actual = Persona.objects.filter(pk=self.instance.persona_id).select_related('tipo_documento')
                qs = (actual | qs).distinct()
            self.fields['persona'].queryset = qs
            self.fields['persona'].widget.attrs['class'] = 'field-input'
            self.fields['persona'].label = 'Persona registrada'
            self.fields['persona'].empty_label = 'Seleccione una persona registrada'
            self.fields['persona'].label_from_instance = self._persona_label
        if 'rol' in self.fields:
            self.fields['rol'].queryset = Rol.objects.all().order_by('id_rol')
        if 'estado_usuario' in self.fields:
            self.fields['estado_usuario'].queryset = EstadoUsuario.objects.all().order_by('id_estado_usuario')
            activo = EstadoUsuario.objects.filter(nombre__iexact='Activo').first() or EstadoUsuario.objects.first()
            if not self.instance.pk and activo:
                self.fields['estado_usuario'].initial = activo
        if self.instance.pk:
            self.fields['password1'].help_text = (
                'Déjalo en blanco para conservar la contraseña actual. '
                f'{AYUDA_CONTRASENA}'
            )
        else:
            self.fields['password1'].required = True
            self.fields['password2'].required = True

    @staticmethod
    def _persona_label(persona):
        tipo_documento = getattr(persona.tipo_documento, 'abreviatura', '') or persona.tipo_documento.nombre
        return (
            f'{persona.nombres} {persona.apellidos} · '
            f'{tipo_documento} {persona.numero_documento}'
        )

    def clean_username(self):
        username = (self.cleaned_data.get('username') or '').strip()
        if not username:
            raise forms.ValidationError('Ingresa un nombre de usuario.')
        qs = Usuario.objects.filter(username__iexact=username)
        if self.instance and getattr(self.instance, 'pk', None):
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('Este nombre de usuario ya está en uso.')
        return username

    def clean(self):
        data = super().clean()
        p1, p2 = data.get('password1'), data.get('password2')
        if p1 != p2:
            self.add_error('password2', 'Las contraseñas no coinciden.')
        if not self.instance.pk and not p1:
            self.add_error('password1', 'La contraseña es obligatoria.')
        if p1 and not self.errors.get('password1'):
            from django.contrib.auth.password_validation import validate_password
            try:
                validate_password(p1)
            except forms.ValidationError as error:
                self.add_error('password1', error)
        persona = data.get('persona')
        if persona:
            linked = Usuario.objects.filter(persona=persona).exclude(pk=getattr(self.instance, 'pk', None)).exists()
            if linked:
                self.add_error('persona', 'Esta persona ya tiene un usuario asignado.')
        return data

    def save(self, commit=True):
        from apps.core.seguridad.autenticacion_esquema import set_schema_password
        obj = super().save(commit=False)
        p1 = self.cleaned_data.get('password1')
        if p1:
            obj.password = set_schema_password(p1)
        if commit:
            obj.save()
            if p1:
                from django.utils import timezone

                from apps.recuperacion.models import SolicitudRecuperacion

                SolicitudRecuperacion.objects.filter(
                    usuario_id=obj.pk,
                    completada_en__isnull=True,
                ).update(completada_en=timezone.now())
        return obj
