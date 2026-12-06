from django import forms

from apps.core.formularios.validacion import ValidatedForm

MAX_TAMANO_ARCHIVO = 5 * 1024 * 1024


class ArchivoExcelForm(ValidatedForm):
    archivo = forms.FileField(
        label='Archivo Excel (.xlsx)',
        widget=forms.ClearableFileInput(attrs={
            'accept': '.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        }),
    )

    def clean_archivo(self):
        archivo = self.cleaned_data['archivo']
        if not archivo.name.lower().endswith('.xlsx'):
            raise forms.ValidationError('Sube un archivo de Excel con extensión .xlsx.')
        if archivo.size > MAX_TAMANO_ARCHIVO:
            raise forms.ValidationError('El archivo no puede superar los 5 MB.')
        return archivo
