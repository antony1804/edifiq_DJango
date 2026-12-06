from django import forms
from django.utils import timezone
from apps.core.formularios.validacion import ValidatedForm
from apps.core.models import TipoServicio
from apps.recibos.models import Recibo
from apps.residentes.models import Torre
from apps.core.formularios.base import StyledForm
from apps.core.formularios.base import apartamentos_asignados_activos


class ReciboForm(StyledForm):
    class Meta:
        model = Recibo
        fields = [
            'tipo_servicio', 'apartamento', 'periodo', 'fecha_emision',
        ]
        labels = {
            'tipo_servicio': 'Servicio',
            'apartamento': 'Apartamento',
            'periodo': 'Periodo',
            'fecha_emision': 'Fecha de llegada',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['tipo_servicio'].queryset = TipoServicio.objects.filter(
            nombre__in=('Administración', 'Agua', 'Luz', 'Gas', 'Internet')
        ).order_by('id_tipo_servicio')
        self.fields['apartamento'].queryset = apartamentos_asignados_activos()
        self.fields['periodo'].widget.attrs['placeholder'] = 'Ej.: 2026-11'

    def clean(self):
        data = super().clean()
        servicio = data.get('tipo_servicio')
        apartamento = data.get('apartamento')
        periodo = data.get('periodo')
        if servicio and apartamento and periodo:
            recibos_duplicados = Recibo.objects.filter(
                tipo_servicio=servicio,
                apartamento=apartamento,
                periodo=periodo,
            )
            if self.instance.pk:
                recibos_duplicados = recibos_duplicados.exclude(pk=self.instance.pk)
            if recibos_duplicados.exists():
                self.add_error(
                    'periodo',
                    'Ya existe un recibo de ese servicio y periodo para el apartamento.',
                )
        return data


class RecibosMasivosForm(ValidatedForm):
    torre = forms.ModelChoiceField(
        label='Torre',
        queryset=Torre.objects.none(),
        widget=forms.Select(attrs={'class': 'field-input'}),
    )
    tipo_servicio = forms.ModelChoiceField(
        label='Servicio',
        queryset=TipoServicio.objects.none(),
        widget=forms.Select(attrs={'class': 'field-input'}),
    )
    periodo = forms.CharField(
        label='Periodo',
        max_length=20,
        widget=forms.TextInput(attrs={
            'class': 'field-input',
            'placeholder': 'Ej.: 2026-11',
        }),
    )
    fecha_emision = forms.DateField(
        label='Fecha de llegada',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'field-input'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['torre'].queryset = Torre.objects.filter(
            pk__in=apartamentos_asignados_activos().values('torre_id')
        ).order_by('nombre_torre')
        self.fields['tipo_servicio'].queryset = TipoServicio.objects.filter(
            nombre__in=('Administración', 'Agua', 'Luz', 'Gas', 'Internet')
        ).order_by('id_tipo_servicio')
        self.fields['fecha_emision'].initial = timezone.localdate()
