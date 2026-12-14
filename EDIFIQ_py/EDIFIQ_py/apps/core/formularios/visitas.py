from django import forms
from django.utils import timezone
from apps.visitas.models import Visita
from apps.core.formularios.base import StyledForm
from apps.core.formularios.base import apartamentos_asignados_activos
from apps.core.validaciones_documento import mensaje_validacion_documento


class VisitaForm(StyledForm):
    estado_display = forms.CharField(
        label='Estado de la visita',
        required=False,
        disabled=True,
    )

    class Meta:
        model = Visita
        fields = [
            'tipo_visita', 'tipo_documento', 'nombre_visitante', 'documento_visitante',
            'motivo_visita', 'apartamento', 'fecha_ingreso', 'fecha_salida',
        ]

    def __init__(self, *args, rol_actual=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.rol_actual = rol_actual
        if rol_actual in ('Administrador', 'Vigilante'):
            self.fields['apartamento'].queryset = apartamentos_asignados_activos()
        if not getattr(self.instance, 'pk', None):
            ingreso_minimo = timezone.localtime(timezone.now()).replace(
                second=0,
                microsecond=0,
            )
            ingreso_minimo_texto = ingreso_minimo.strftime('%Y-%m-%dT%H:%M')
            self.fields['fecha_ingreso'].initial = ingreso_minimo_texto
            self.fields['fecha_ingreso'].widget.attrs['min'] = ingreso_minimo_texto
            self.fields['fecha_salida'].widget.attrs['min'] = ingreso_minimo_texto
            self.fields['estado_display'].initial = (
                'Autorizada' if rol_actual == 'Residente' else 'Pendiente por autorizar'
            )
        else:
            fecha_ingreso_actual = getattr(self.instance, 'fecha_ingreso', None)
            if fecha_ingreso_actual:
                self.fields['fecha_salida'].widget.attrs['min'] = timezone.localtime(
                    fecha_ingreso_actual
                ).strftime('%Y-%m-%dT%H:%M')
            estado_nombre = getattr(
                getattr(self.instance, 'estado_visita', None),
                'nombre',
                '',
            )
            if estado_nombre in ('Finalizada', 'Cancelada'):
                display = estado_nombre
            elif getattr(self.instance, 'autorizada', False):
                display = 'Autorizada'
            else:
                display = 'Pendiente por autorizar'
            self.fields['estado_display'].initial = display
        if rol_actual == 'Residente':
            self.fields['fecha_salida'].disabled = True

    def clean_documento_visitante(self):
        val = (self.cleaned_data.get('documento_visitante') or '').strip()
        error = mensaje_validacion_documento(
            self.cleaned_data.get('tipo_documento'),
            val,
        )
        if error:
            raise forms.ValidationError(error)
        return val

    def clean(self):
        d = super().clean()
        fecha_ingreso = d.get('fecha_ingreso')
        fecha_salida = d.get('fecha_salida')
        if not getattr(self.instance, 'pk', None) and fecha_ingreso:
            ahora = timezone.now().replace(second=0, microsecond=0)
            if fecha_ingreso < ahora:
                self.add_error(
                    'fecha_ingreso',
                    'La fecha y hora de ingreso no puede ser anterior a la fecha actual.',
                )
        if fecha_ingreso and fecha_salida and fecha_salida < fecha_ingreso:
            self.add_error(
                'fecha_salida',
                'La fecha y hora de salida no puede ser anterior a la fecha de ingreso.',
            )
        return d
