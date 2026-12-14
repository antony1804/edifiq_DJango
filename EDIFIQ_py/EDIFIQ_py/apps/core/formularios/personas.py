from django import forms
from apps.core.formularios.validacion import ValidatedForm
from apps.core.models import TipoDocumento
from apps.personas.models import Persona
from apps.residentes.models import Apartamento
from apps.core.formularios.base import StyledForm
from apps.core.validaciones_documento import mensaje_validacion_documento


class PersonaForm(StyledForm):
    class Meta:
        model = Persona
        fields = ['tipo_documento', 'numero_documento', 'nombres', 'apellidos', 'telefono', 'correo', 'activo']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if getattr(self.instance, 'pk', None):
            # Edición (admin/personas): no se permiten cambios en datos sensibles de identidad.
            for name in ('tipo_documento', 'numero_documento', 'nombres', 'apellidos'):
                if name in self.fields:
                    self.fields[name].disabled = True
                    self.fields[name].required = False
            self.fields['activo'].label = 'Persona activa'

    def clean_numero_documento(self):
        if getattr(self.instance, 'pk', None):
            return self.instance.numero_documento
        val = (self.cleaned_data.get('numero_documento') or '').strip()
        error = mensaje_validacion_documento(
            self.cleaned_data.get('tipo_documento'),
            val,
        )
        if error:
            raise forms.ValidationError(error)
        return val

    def clean_tipo_documento(self):
        if getattr(self.instance, 'pk', None):
            return self.instance.tipo_documento
        return self.cleaned_data.get('tipo_documento')

    def clean_nombres(self):
        if getattr(self.instance, 'pk', None):
            return self.instance.nombres
        return (self.cleaned_data.get('nombres') or '').strip()

    def clean_apellidos(self):
        if getattr(self.instance, 'pk', None):
            return self.instance.apellidos
        return (self.cleaned_data.get('apellidos') or '').strip()

    def clean_telefono(self):
        import re
        val = (self.cleaned_data.get('telefono') or '').strip()
        if val and not re.fullmatch(r'\d{10}', val):
            raise forms.ValidationError('El teléfono debe tener exactamente 10 dígitos numéricos.')
        return val or None

    def clean_correo(self):
        val = (self.cleaned_data.get('correo') or '').strip().lower()
        return val or None

    def clean(self):
        data = super().clean()
        td = data.get('tipo_documento') or getattr(self.instance, 'tipo_documento', None)
        nd = data.get('numero_documento') or getattr(self.instance, 'numero_documento', None)
        if td and nd and not getattr(self.instance, 'pk', None):
            qs = Persona.objects.filter(tipo_documento=td, numero_documento=nd)
            if qs.exists():
                self.add_error('numero_documento', 'Ya existe una persona con ese tipo y número de documento.')
        return data


class FamiliarForm(ValidatedForm):
    tipo_documento = forms.ModelChoiceField(
        label='Tipo de documento',
        queryset=TipoDocumento.objects.all().order_by('id_tipo_documento'),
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
        max_length=10,
        required=False,
        widget=forms.TextInput(attrs={'class': 'field-input', 'inputmode': 'numeric'}),
    )
    correo = forms.EmailField(
        label='Correo electrónico',
        max_length=100,
        required=False,
        widget=forms.EmailInput(attrs={'class': 'field-input'}),
    )

    def __init__(self, *args, apartment_ids=(), instance=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance = instance
        if not instance and len(apartment_ids) > 1:
            self.fields['apartamento'] = forms.ModelChoiceField(
                label='Apartamento',
                queryset=Apartamento.objects.filter(pk__in=apartment_ids)
                .select_related('torre')
                .order_by('torre__nombre_torre', 'numero_apartamento'),
                widget=forms.Select(attrs={'class': 'field-input'}),
            )
        if instance:
            persona = instance.persona
            self.initial.update({
                'tipo_documento': persona.tipo_documento_id,
                'numero_documento': persona.numero_documento,
                'nombres': persona.nombres,
                'apellidos': persona.apellidos,
                'telefono': persona.telefono or '',
                'correo': persona.correo or '',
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

    def clean(self):
        data = super().clean()
        tipo_documento = data.get('tipo_documento')
        numero_documento = data.get('numero_documento')
        if tipo_documento and numero_documento and self.instance:
            duplicate = Persona.objects.filter(
                tipo_documento=tipo_documento,
                numero_documento=numero_documento,
            ).exclude(pk=self.instance.persona_id).exists()
            if duplicate:
                self.add_error('numero_documento', 'Ya existe una persona con ese tipo y número de documento.')
        return data
