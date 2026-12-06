from django import forms
from apps.core.formularios.validacion import ValidatedForm
from apps.residentes.models import Torre
from apps.core.formularios.base import StyledForm


class TorreForm(StyledForm):
    class Meta:
        model = Torre
        fields = ['nombre_torre']
        labels = {'nombre_torre': 'Nombre de torre'}

    def clean_nombre_torre(self):
        nombre = (self.cleaned_data.get('nombre_torre') or '').strip()
        torres = Torre.objects.filter(nombre_torre__iexact=nombre)
        if self.instance and self.instance.pk:
            torres = torres.exclude(pk=self.instance.pk)
        if torres.exists():
            raise forms.ValidationError('Ya existe una torre con ese nombre.')
        return nombre


class TorreMasivaForm(ValidatedForm):
    nombre_torre = forms.CharField(label='Nombre de torre', max_length=20, help_text='Ejemplo: Torre A')
    pisos = forms.IntegerField(label='Número de pisos', min_value=1, max_value=70, initial=5)
    apartamentos_por_piso = forms.IntegerField(label='Apartamentos por piso', min_value=1, max_value=100, initial=4)
    primer_piso = forms.IntegerField(label='Primer piso', min_value=1, max_value=70, initial=1)

    def clean(self):
        data = super().clean()
        if data.get('pisos') and data.get('apartamentos_por_piso') and data['pisos'] * data['apartamentos_por_piso'] > 1000:
            raise forms.ValidationError('Máximo 1000 apartamentos por operación.')
        if data.get('nombre_torre'):
            data['nombre_torre'] = data['nombre_torre'].strip()
            if Torre.objects.filter(nombre_torre__iexact=data['nombre_torre']).exists():
                self.add_error('nombre_torre', 'Ya existe una torre con ese nombre.')
        if data.get('pisos') and data.get('primer_piso'):
            ultimo_piso = data['primer_piso'] + data['pisos'] - 1
            if ultimo_piso > 70:
                self.add_error('pisos', 'La torre no puede superar el piso 70.')
        return data
