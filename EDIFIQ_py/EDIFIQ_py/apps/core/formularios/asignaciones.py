from django import forms
from apps.core.seguridad.acceso import resolve_schema_role
from apps.core.formularios.validacion import ValidatedForm
from apps.core.models import TipoResidente
from apps.personas.models import Persona
from apps.residentes.models import Apartamento, ApartamentoPersona
from apps.core.formularios.base import StyledForm


class ApartamentoPersonaForm(StyledForm):
    class Meta:
        model = ApartamentoPersona
        fields = ['apartamento', 'persona', 'tipo_residente', 'fecha_ingreso', 'fecha_salida']


class AsignacionResidenteForm(StyledForm):
    class Meta:
        model = ApartamentoPersona
        fields = ['apartamento', 'persona', 'tipo_residente', 'fecha_ingreso', 'fecha_salida']
        labels = {
            'fecha_ingreso': 'Fecha de ingreso',
            'fecha_salida': 'Fecha de salida (opcional)',
        }
        widgets = {
            'fecha_ingreso': forms.DateInput(attrs={'type': 'date'}),
            'fecha_salida': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario

        self.fields['apartamento'].queryset = Apartamento.objects.select_related('torre').order_by(
            'torre__nombre_torre', 'numero_apartamento'
        )
        self.fields['persona'].queryset = Persona.objects.select_related('tipo_documento').order_by('apellidos', 'nombres')
        tipos = TipoResidente.objects.filter(
            nombre__in=['Propietario', 'Arrendatario', 'Familiar']
        ).order_by('id_tipo_residente')
        self.fields['tipo_residente'].queryset = tipos if tipos.exists() else TipoResidente.objects.all().order_by('id_tipo_residente')
        self.fields['fecha_salida'].required = False

        rol_nombre = None
        if usuario is not None:
            try:
                from apps.core.seguridad.acceso import resolve_schema_role
                _rol, rol_nombre, _slug = resolve_schema_role(usuario)
            except Exception:
                rol_nombre = getattr(usuario, 'rol_nombre', None)
        if usuario and rol_nombre == 'Residente':
            try:
                from apps.core.seguridad.acceso import apartamentos_autorizados
                ids = apartamentos_autorizados(usuario)
                self.fields['apartamento'].queryset = Apartamento.objects.filter(pk__in=ids).select_related('torre').order_by(
                    'torre__nombre_torre', 'numero_apartamento'
                )
            except Exception:
                pass

        if getattr(self.instance, 'apartamento_id', None) and getattr(self.instance, 'persona_id', None):
            self.fields['apartamento'].disabled = True
            self.fields['persona'].disabled = True

    def clean(self):
        data = super().clean()
        apartamento = data.get('apartamento')
        persona = data.get('persona')
        fecha_ingreso = data.get('fecha_ingreso')
        fecha_salida = data.get('fecha_salida')

        if fecha_ingreso and fecha_salida and fecha_salida < fecha_ingreso:
            self.add_error('fecha_salida', 'La fecha de salida no puede ser anterior a la fecha de ingreso.')

        if apartamento and persona:
            qs = ApartamentoPersona.objects.filter(apartamento=apartamento, persona=persona)
            if getattr(self.instance, 'apartamento_id', None) and getattr(self.instance, 'persona_id', None):
                qs = qs.exclude(apartamento_id=self.instance.apartamento_id, persona_id=self.instance.persona_id)
            if qs.exists():
                self.add_error(None, 'Ya existe una asignación para esta persona en el apartamento seleccionado.')

        rol_nombre = None
        if getattr(self, 'usuario', None) is not None:
            try:
                from apps.core.seguridad.acceso import resolve_schema_role, apartamentos_autorizados
                _rol, rol_nombre, _slug = resolve_schema_role(self.usuario)
                if rol_nombre == 'Residente' and apartamento and apartamento.pk not in apartamentos_autorizados(self.usuario):
                    self.add_error('apartamento', 'No puedes modificar otro apartamento.')
            except Exception:
                pass

        return data


class ReasignacionResidenteForm(ValidatedForm):
    apartamento = forms.ModelChoiceField(
        label='Apartamento',
        queryset=Apartamento.objects.none(),
        empty_label='Seleccione un apartamento',
        widget=forms.Select(attrs={'class': 'field-input'}),
    )
    tipo_residente = forms.ModelChoiceField(
        label='Tipo de residente',
        queryset=TipoResidente.objects.none(),
        empty_label='Seleccione un tipo de residente',
        widget=forms.Select(attrs={'class': 'field-input'}),
    )
    fecha_ingreso = forms.DateField(
        label='Fecha de ingreso',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'field-input'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['apartamento'].queryset = (
            Apartamento.objects.filter(activo=True)
            .select_related('torre')
            .order_by('torre__nombre_torre', 'numero_apartamento')
        )
        self.fields['tipo_residente'].queryset = TipoResidente.objects.filter(
            nombre__in=('Propietario', 'Arrendatario', 'Familiar')
        ).order_by('id_tipo_residente')
