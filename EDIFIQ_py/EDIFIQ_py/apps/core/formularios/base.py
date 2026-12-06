from django import forms
from django.utils import timezone
from apps.core.formularios.validacion import ValidatedModelForm
from apps.residentes.models import Apartamento, ApartamentoPersona


def apartamentos_asignados_activos():
    return (
        Apartamento.objects.filter(
            activo=True,
            pk__in=ApartamentoPersona.objects.filter(
                fecha_salida__isnull=True
            ).values('apartamento_id'),
        )
        .select_related('torre')
        .order_by('torre__nombre_torre', 'numero_apartamento')
    )


class StyledForm(ValidatedModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'field-input')
            if isinstance(field, forms.DateTimeField):
                field.widget = forms.DateTimeInput(
                    attrs={'type': 'datetime-local', 'class': 'field-input'},
                    format='%Y-%m-%dT%H:%M',
                )
                field.input_formats = ['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S']
            elif isinstance(field, forms.DateField):
                field.widget = forms.DateInput(attrs={'type': 'date', 'class': 'field-input'}, format='%Y-%m-%d')
            elif isinstance(field, forms.TimeField):
                field.widget = forms.TimeInput(attrs={'type': 'time', 'class': 'field-input'}, format='%H:%M')
                field.input_formats = ['%H:%M', '%H:%M:%S']
        for name, field in self.fields.items():
            if isinstance(field, forms.DateTimeField) and getattr(self.instance, 'pk', None):
                val = getattr(self.instance, name, None)
                if val:
                    try:
                        self.initial[name] = timezone.localtime(val).strftime('%Y-%m-%dT%H:%M')
                    except Exception:
                        self.initial[name] = val.strftime('%Y-%m-%dT%H:%M')
