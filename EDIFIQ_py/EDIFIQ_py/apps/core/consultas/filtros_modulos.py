from datetime import date, datetime, time
from django.db.models import Q
from django.utils import timezone


def _parse_iso_date(value):
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def apply_visita_filters(request, queryset):
    tipo = request.GET.get('visita_tipo', '').strip()
    estado = request.GET.get('visita_estado', '').strip()
    torre = request.GET.get('visita_torre', '').strip()
    ingreso_desde = request.GET.get('ingreso_desde', '').strip()
    salida_desde = request.GET.get('salida_desde', '').strip()

    if tipo.isdecimal():
        queryset = queryset.filter(tipo_visita_id=int(tipo))
    if torre.isdecimal():
        queryset = queryset.filter(apartamento__torre_id=int(torre))
    if estado == 'pendiente':
        queryset = queryset.filter(autorizada=False).exclude(
            estado_visita__nombre__in=('Ingresó', 'Finalizada', 'Cancelada')
        )
    elif estado == 'autorizada':
        queryset = queryset.filter(
            Q(autorizada=True) | Q(estado_visita__nombre='Ingresó')
        ).exclude(
            estado_visita__nombre__in=('Finalizada', 'Cancelada')
        ).filter(fecha_salida__isnull=True)
    elif estado == 'finalizada':
        queryset = queryset.filter(
            Q(estado_visita__nombre='Finalizada')
            | Q(fecha_salida__isnull=False)
        )
    elif estado == 'cancelada':
        queryset = queryset.filter(estado_visita__nombre='Cancelada')

    ingreso_date = _parse_iso_date(ingreso_desde)
    salida_date = _parse_iso_date(salida_desde)
    if ingreso_date:
        inicio_ingreso = timezone.make_aware(
            datetime.combine(ingreso_date, time.min),
            timezone.get_current_timezone(),
        )
        queryset = queryset.filter(fecha_ingreso__gte=inicio_ingreso)
    if salida_date:
        inicio_salida = timezone.make_aware(
            datetime.combine(salida_date, time.min),
            timezone.get_current_timezone(),
        )
        queryset = queryset.filter(fecha_salida__gte=inicio_salida)
    return queryset


def apply_reserva_filters(request, queryset):
    zona = request.GET.get('reserva_zona', '').strip()
    estado = request.GET.get('reserva_estado', '').strip()
    fecha_desde = request.GET.get('reserva_desde', '').strip()
    fecha_hasta = request.GET.get('reserva_hasta', '').strip()
    invitados_minimos = request.GET.get('invitados_minimos', '').strip()

    if zona.isdecimal():
        queryset = queryset.filter(zona_id=int(zona))
    if estado in ('Pendiente', 'Aprobada', 'Cancelada'):
        queryset = queryset.filter(estado_reserva__nombre=estado)

    fecha_desde_value = _parse_iso_date(fecha_desde)
    fecha_hasta_value = _parse_iso_date(fecha_hasta)
    if fecha_desde_value:
        queryset = queryset.filter(fecha_reserva__gte=fecha_desde_value)
    if fecha_hasta_value:
        queryset = queryset.filter(fecha_reserva__lte=fecha_hasta_value)
    if invitados_minimos.isdecimal():
        queryset = queryset.filter(
            cantidad_invitados__gte=int(invitados_minimos)
        )
    return queryset


def apply_recibo_filters(request, queryset, role_name):
    service = request.GET.get('recibo_servicio', '').strip()
    status = request.GET.get('recibo_estado', '').strip()
    tower = request.GET.get('recibo_torre', '').strip()
    month = request.GET.get('recibo_mes', '').strip()
    year = request.GET.get('recibo_anio', '').strip()

    if service.isdecimal():
        queryset = queryset.filter(tipo_servicio_id=int(service))
    if status:
        queryset = queryset.filter(estado_recibo__nombre=status)
    if role_name != 'Residente' and tower.isdecimal():
        queryset = queryset.filter(apartamento__torre_id=int(tower))
    if month.isdecimal() and 1 <= int(month) <= 12:
        queryset = queryset.filter(fecha_emision__month=int(month))
    if year.isdecimal() and 1 <= int(year) <= 9999:
        queryset = queryset.filter(fecha_emision__year=int(year))
    return queryset
