import re

from django import forms

from apps.core.formularios.validacion import ValidatedForm
from apps.core.models import Usuario
from apps.residentes.models import Apartamento, ApartamentoPersona

from apps.recuperacion.models import SolicitudRecuperacion


class SolicitudRecuperacionForm(ValidatedForm):
    username = forms.CharField(
        label='Nombre de usuario',
        max_length=50,
        widget=forms.TextInput(attrs={'autocomplete': 'username'}),
    )
    numero_documento = forms.CharField(
        label='Número de documento',
        max_length=10,
        widget=forms.TextInput(attrs={'inputmode': 'numeric'}),
    )
    apartamento = forms.ModelChoiceField(
        label='Apartamento',
        queryset=Apartamento.objects.none(),
        empty_label='Seleccione su apartamento',
    )
    correo = forms.EmailField(label='Correo electrónico', max_length=100)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['apartamento'].queryset = (
            Apartamento.objects.filter(
                activo=True,
                vinculos_persona__fecha_salida__isnull=True,
            )
            .select_related('torre')
            .distinct()
            .order_by('torre__nombre_torre', 'numero_apartamento')
        )
        self.fields['apartamento'].label_from_instance = (
            self._label_apartamento
        )
        for field in self.fields.values():
            field.widget.attrs['class'] = 'field-input'
        self.fields['numero_documento'].widget.attrs.update({
            'placeholder': 'Ej: 1234567890',
            'autocomplete': 'off',
        })
        self.fields['correo'].widget.attrs.update({
            'autocomplete': 'email',
        })

    @staticmethod
    def _label_apartamento(apartamento):
        return (
            f'{apartamento.torre.nombre_torre} - '
            f'{apartamento.numero_apartamento}'
        )

    def clean_numero_documento(self):
        numero = (self.cleaned_data.get('numero_documento') or '').strip()
        if not re.fullmatch(r'\d{1,10}', numero):
            raise forms.ValidationError(
                'El documento debe contener solo números y tener entre 1 y 10 dígitos.'
            )
        return numero

    def clean_correo(self):
        return (self.cleaned_data.get('correo') or '').strip().lower()

    def clean_username(self):
        return (self.cleaned_data.get('username') or '').strip()

    def guardar_solicitud(self):
        datos = self.cleaned_data
        usuario = Usuario.objects.select_related(
            'persona',
            'persona__tipo_documento',
        ).filter(
            username__iexact=datos['username'],
            persona__numero_documento=datos['numero_documento'],
            persona__correo__iexact=datos['correo'],
            persona__activo=True,
            estado_usuario__nombre__iexact='Activo',
        ).first()
        persona = usuario.persona if usuario else None

        apartment_label = self._label_apartamento(datos['apartamento'])
        if usuario and not ApartamentoPersona.objects.filter(
            persona_id=persona.pk,
            apartamento=datos['apartamento'],
            fecha_salida__isnull=True,
        ).exists():
            usuario = None

        return SolicitudRecuperacion.objects.create(
            username=datos['username'],
            tipo_documento=self._label_tipo_documento(
                persona.tipo_documento if persona else None
            ),
            numero_documento=datos['numero_documento'],
            nombres=persona.nombres if persona else '',
            apellidos=persona.apellidos if persona else '',
            apartamento=apartment_label,
            apartamento_id=datos['apartamento'].pk,
            correo=datos['correo'],
            usuario_id=usuario.pk if usuario else None,
        )

    @staticmethod
    def _label_tipo_documento(tipo_documento):
        if tipo_documento is None:
            return ''
        return (
            f'{tipo_documento.abreviatura} - {tipo_documento.nombre}'
            if tipo_documento.abreviatura
            else tipo_documento.nombre
        )
