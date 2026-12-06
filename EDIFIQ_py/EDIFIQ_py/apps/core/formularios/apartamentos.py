from django import forms
from django.db.models import Max
from apps.residentes.models import Apartamento
from apps.core.formularios.base import StyledForm


class ApartamentoForm(StyledForm):
    class Meta:
        model = Apartamento
        fields = ['torre', 'numero_apartamento', 'piso', 'activo']
        labels = {
            'numero_apartamento': 'Número de apartamento',
            'activo': 'Activo',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['piso'].max_value = 70
        self.fields['piso'].widget.attrs['max'] = 70

    def clean_numero_apartamento(self):
        val = (self.cleaned_data.get('numero_apartamento') or '').strip()
        if not val:
            raise forms.ValidationError('Ingresa el número de apartamento.')
        return val

    def clean(self):
        data = super().clean()
        torre = data.get('torre')
        numero = data.get('numero_apartamento')
        if torre and numero:
            qs = Apartamento.objects.filter(torre=torre, numero_apartamento=numero)
            if self.instance and getattr(self.instance, 'pk', None):
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error('numero_apartamento', 'Ya existe un apartamento con ese número en la torre seleccionada.')
        piso = data.get('piso')
        if torre and piso is not None:
            piso_maximo = Apartamento.objects.filter(torre=torre).aggregate(
                max_piso=Max('piso')
            )['max_piso'] or 1
            piso_maximo = min(piso_maximo, 70)
            if piso > piso_maximo:
                self.add_error(
                    'piso',
                    f'El piso no puede superar el máximo registrado para esta torre ({piso_maximo}).',
                )
        return data
