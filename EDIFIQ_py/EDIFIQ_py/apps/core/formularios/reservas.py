from datetime import datetime, timedelta
import re
from django import forms
from django.utils import timezone
from apps.core.models import EstadoReserva
from apps.reservas.models import Reserva, ZonaComun
from apps.residentes.models import Apartamento, ApartamentoPersona
from apps.core.formularios.base import StyledForm


class ReservaForm(StyledForm):
    class Meta:
        model = Reserva
        fields = [
            'zona', 'apartamento', 'fecha_reserva', 'cantidad_invitados',
            'hora_inicio', 'hora_fin', 'estado_reserva',
        ]

    def __init__(self, *args, rol_actual=None, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.rol_actual = rol_actual
        self.fields['zona'].queryset = ZonaComun.objects.all().order_by('nombre')
        self.fields['zona'].label = 'Zona común'
        self.fields['apartamento'].queryset = Apartamento.objects.filter(activo=True).select_related(
            'torre'
        ).order_by('torre__nombre_torre', 'numero_apartamento')
        self.fields['apartamento'].label = 'Apartamento'
        self.fields['fecha_reserva'].label = 'Fecha'
        self.fields['fecha_reserva'].widget.attrs['min'] = timezone.localdate().isoformat()
        self.fields['cantidad_invitados'].label = 'Número de invitados'
        self.fields['hora_inicio'].label = 'Hora de inicio'
        self.fields['hora_fin'].label = 'Hora de fin'
        self.fields['hora_fin'].help_text = (
            'Si la hora de fin es menor que la de inicio, se entiende que termina al día siguiente.'
        )
        if rol_actual == 'Residente':
            from apps.core.seguridad.acceso import apartamentos_autorizados

            apartment_ids = apartamentos_autorizados(usuario)
            self.fields['apartamento'].queryset = Apartamento.objects.filter(
                pk__in=apartment_ids, activo=True
            ).select_related('torre').order_by('torre__nombre_torre', 'numero_apartamento')
            self.fields.pop('estado_reserva')
            if len(apartment_ids) == 1:
                self.fields.pop('apartamento')
                self.order_fields([
                    'zona', 'fecha_reserva', 'hora_inicio',
                    'hora_fin', 'cantidad_invitados',
                ])
            else:
                self.order_fields([
                    'zona', 'apartamento', 'fecha_reserva', 'hora_inicio',
                    'hora_fin', 'cantidad_invitados',
                ])
        else:
            if rol_actual == 'Administrador':
                apartamentos_con_residentes = ApartamentoPersona.objects.filter(
                    fecha_salida__isnull=True,
                    apartamento__activo=True,
                    persona__activo=True,
                ).values_list('apartamento_id', flat=True)
                self.fields['apartamento'].queryset = self.fields['apartamento'].queryset.filter(
                    pk__in=apartamentos_con_residentes
                )
            self.fields['estado_reserva'].queryset = EstadoReserva.objects.filter(
                nombre__in=('Pendiente', 'Aprobada', 'Cancelada')
            ).order_by('id_estado_reserva')
            self.fields['estado_reserva'].label = 'Estado'
            if not getattr(self.instance, 'pk', None):
                self.fields['estado_reserva'].initial = EstadoReserva.objects.filter(
                    nombre__iexact='Pendiente'
                ).first()
            self.order_fields([
                'zona', 'apartamento', 'fecha_reserva', 'cantidad_invitados',
                'hora_inicio', 'hora_fin', 'estado_reserva',
            ])

    def clean_periodo(self):
        periodo = (self.cleaned_data.get('periodo') or '').strip()
        if not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])', periodo):
            raise forms.ValidationError('Usa el formato AAAA-MM, por ejemplo 2026-11.')
        return periodo

    def clean(self):
        data = super().clean()
        fecha = data.get('fecha_reserva')
        hi = data.get('hora_inicio')
        hf = data.get('hora_fin')
        zona = data.get('zona')
        estado = data.get('estado_reserva') or getattr(self.instance, 'estado_reserva', None)
        if fecha and fecha < timezone.localdate():
            self.add_error('fecha_reserva', 'La fecha no puede ser anterior a hoy.')
        if hi and hf and hf == hi:
            raise forms.ValidationError('La hora de inicio y de fin no pueden ser iguales.')
        cancelada = bool(estado and getattr(estado, 'nombre', '').lower() == 'cancelada')
        if zona and fecha and hi and hf and fecha >= timezone.localdate() and not cancelada:
            if reserva_tiene_conflicto_aprobado(
                zona,
                fecha,
                hi,
                hf,
                exclude_pk=getattr(self.instance, 'pk', None),
            ):
                raise forms.ValidationError(
                    'La zona ya tiene una reserva aprobada que se cruza con ese horario.'
                )
        return data


def reserva_tiene_conflicto_aprobado(zona, fecha, hora_inicio, hora_fin, exclude_pk=None):
    inicio = datetime.combine(fecha, hora_inicio)
    fin = datetime.combine(fecha, hora_fin)
    if hora_fin <= hora_inicio:
        fin += timedelta(days=1)

    conflictos = Reserva.objects.filter(
        zona=zona,
        fecha_reserva__gte=fecha - timedelta(days=1),
        fecha_reserva__lte=fecha + timedelta(days=1),
        estado_reserva__nombre__iexact='Aprobada',
    )
    if exclude_pk is not None:
        conflictos = conflictos.exclude(pk=exclude_pk)
    for reserva in conflictos:
        reserva_inicio = datetime.combine(reserva.fecha_reserva, reserva.hora_inicio)
        reserva_fin = datetime.combine(reserva.fecha_reserva, reserva.hora_fin)
        if reserva.hora_fin <= reserva.hora_inicio:
            reserva_fin += timedelta(days=1)
        if inicio < reserva_fin and fin > reserva_inicio:
            return True
    return False
