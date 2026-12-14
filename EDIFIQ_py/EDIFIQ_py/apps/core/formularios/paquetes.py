from datetime import timedelta

from django import forms
from django.utils import timezone
from apps.core.models import EstadoPaquete
from apps.paquetes.models import Paquete
from apps.personas.models import Persona
from apps.residentes.models import Apartamento, ApartamentoPersona
from apps.core.formularios.base import StyledForm
from apps.core.formularios.base import apartamentos_asignados_activos


class PaqueteForm(StyledForm):
    """Registro/edición de paquetes (admin/vigilante). La recepción se registra con fecha y hora."""

    class Meta:
        model = Paquete
        fields = ['descripcion', 'remitente', 'apartamento', 'estado_paquete', 'fecha_recepcion']
        labels = {
            'descripcion': 'Paquete / descripción',
            'fecha_recepcion': 'Fecha y hora de recepción',
            'estado_paquete': 'Estado',
        }

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        if 'estado_paquete' in self.fields:
            self.fields['estado_paquete'].queryset = EstadoPaquete.objects.all().order_by('id_estado_paquete')
            recibido = EstadoPaquete.objects.filter(nombre__iexact='Recibido').first()
            if not getattr(self.instance, 'pk', None):
                # Registrar: siempre se recibe ahora; estado inicial Recibido (pendiente por entregar).
                if 'fecha_recepcion' in self.fields:
                    self.fields['fecha_recepcion'].initial = timezone.localtime(timezone.now()).strftime('%Y-%m-%dT%H:%M')
                    self.fields['fecha_recepcion'].required = True
                    now_local = timezone.localtime(timezone.now())
                    max_recepcion = now_local.replace(second=0, microsecond=0)
                    min_recepcion = now_local.replace(
                        hour=0,
                        minute=0,
                        microsecond=0,
                        second=0,
                    ) - timedelta(days=7)
                    self.fields['fecha_recepcion'].widget.attrs.update({
                        'min': min_recepcion.strftime('%Y-%m-%dT%H:%M'),
                        'max': max_recepcion.strftime('%Y-%m-%dT%H:%M'),
                    })
                if recibido:
                    self.fields['estado_paquete'].initial = recibido
        if 'apartamento' in self.fields:
            if not getattr(self.instance, 'pk', None):
                self.fields['apartamento'].queryset = apartamentos_asignados_activos()
            else:
                self.fields['apartamento'].queryset = Apartamento.objects.select_related(
                    'torre'
                ).order_by('torre__nombre_torre', 'numero_apartamento')
        # En edición no se modifica la recepción original ni el apartamento/estado desde este form básico;
        # la entrega se gestiona con la acción "Entregar".
        if getattr(self.instance, 'pk', None):
            if 'fecha_recepcion' in self.fields:
                self.fields['fecha_recepcion'].disabled = True
            if 'estado_paquete' in self.fields:
                self.fields['estado_paquete'].disabled = True

    def clean_fecha_recepcion(self):
        fecha = self.cleaned_data.get('fecha_recepcion')
        if not fecha or getattr(self.instance, 'pk', None):
            return fecha

        ahora = timezone.localtime(timezone.now())
        fecha_local = (
            timezone.localtime(fecha)
            if timezone.is_aware(fecha)
            else timezone.make_aware(fecha, timezone.get_current_timezone())
        )
        fecha_minima = ahora.replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        ) - timedelta(days=7)
        if fecha_local < fecha_minima:
            raise forms.ValidationError(
                'La recepción del paquete no puede tener más de 7 días de antigüedad.'
            )
        if fecha_local > ahora:
            raise forms.ValidationError(
                'La fecha y hora de recepción no puede ser futura.'
            )
        return fecha

    def clean(self):
        data = super().clean()
        # Asegurar estado Recibido al crear si no se envió.
        if not getattr(self.instance, 'pk', None) and not data.get('estado_paquete'):
            recibido = EstadoPaquete.objects.filter(nombre__iexact='Recibido').first()
            if recibido:
                data['estado_paquete'] = recibido
        return data


class PaqueteEntregaForm(StyledForm):
    """Entrega de paquete: persona que recibe (del apartamento), fecha/hora exacta y observación opcional."""

    observacion = forms.CharField(
        label='Observación (opcional)',
        required=False,
        widget=forms.Textarea(attrs={'class': 'field-input', 'rows': 3, 'placeholder': 'Observación de la entrega (si es necesario)'}),
    )

    class Meta:
        model = Paquete
        fields = ['persona', 'fecha_entrega', 'observacion']
        labels = {
            'persona': 'Persona que recibe',
            'fecha_entrega': 'Fecha y hora de entrega',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        now_local = timezone.localtime(timezone.now())
        min_dt = now_local.replace(hour=0, minute=0, second=0, microsecond=0).strftime('%Y-%m-%dT%H:%M')
        if 'fecha_entrega' in self.fields:
            self.fields['fecha_entrega'].required = True
            self.fields['fecha_entrega'].widget.attrs['min'] = min_dt
            self.fields['fecha_entrega'].widget.attrs['step'] = '60'
            if not self.initial.get('fecha_entrega') and not getattr(self.instance, 'fecha_entrega', None):
                self.initial['fecha_entrega'] = now_local.strftime('%Y-%m-%dT%H:%M')

        apt_id = getattr(self.instance, 'apartamento_id', None)
        persona_ids = []
        if apt_id:
            persona_ids = list(
                ApartamentoPersona.objects.filter(apartamento_id=apt_id, fecha_salida__isnull=True)
                .values_list('persona_id', flat=True).distinct()
            )
        qs = Persona.objects.select_related('tipo_documento').filter(pk__in=persona_ids).order_by('apellidos', 'nombres')
        if 'persona' in self.fields:
            self.fields['persona'].queryset = qs
            self.fields['persona'].required = True
            self.fields['persona'].label = 'Persona que recibe'
            self.fields['persona'].empty_label = 'Seleccione la persona que recibe'
            # incluir persona actual si ya estaba asignada (histórico)
            if getattr(self.instance, 'persona_id', None) and not qs.filter(pk=self.instance.persona_id).exists():
                self.fields['persona'].queryset = (Persona.objects.filter(pk=self.instance.persona_id) | qs).distinct()

    def clean_fecha_entrega(self):
        val = self.cleaned_data.get('fecha_entrega')
        if not val:
            return val
        now_local = timezone.localtime(timezone.now())
        today_start = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
        # comparar en hora local
        try:
            val_local = timezone.localtime(val) if timezone.is_aware(val) else val
        except Exception:
            val_local = val
        if val_local < today_start:
            raise forms.ValidationError('La fecha/hora de entrega no puede ser anterior a hoy.')
        recep = getattr(self.instance, 'fecha_recepcion', None)
        if recep:
            try:
                r_local = timezone.localtime(recep) if timezone.is_aware(recep) else recep
                if val_local < r_local:
                    raise forms.ValidationError('La entrega no puede ser anterior a la recepción del paquete.')
            except Exception:
                pass
        return val

    def save(self, commit=True):
        obj = super().save(commit=False)
        obs = (self.cleaned_data.get('observacion') or '').strip()
        # Sin columna de observación en esquema: se anexa a la descripción si se proporciona.
        if obs:
            base = (obj.descripcion or '').strip()
            marker = f"Observación entrega: {obs}"
            if marker not in base:
                obj.descripcion = (base + ("\n" if base else "") + marker).strip()[:200]
        entregado = EstadoPaquete.objects.filter(nombre__iexact='Entregado').first()
        if entregado:
            obj.estado_paquete = entregado
        if commit:
            obj.save()
        return obj
