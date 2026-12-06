from apps.core.vistas.comunes import _estado_nombre, allowed, role_required_view
from django.contrib import messages
from django.db import transaction
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from apps.core.models import EstadoReserva
from apps.reservas.models import Reserva
from apps.core.seguridad.acceso import apartamentos_autorizados, login_required, resolve_schema_role
from apps.core.forms import reserva_tiene_conflicto_aprobado
from apps.core.servicios.notificaciones.correo import schedule_reservation_approved_email, schedule_reservation_not_confirmed_email


@login_required
@require_POST
@transaction.atomic
def reserva_aprobar_view(request, slug, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug != 'reservas':
        raise Http404
    _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
    if rol_nombre != 'Administrador':
        return HttpResponseForbidden('Solo el administrador puede aprobar reservas')
    if not allowed(request.user, slug, 'editar'):
        return HttpResponseForbidden('Sin permiso para aprobar reservas')
    reserva = get_object_or_404(Reserva, pk=pk)
    estado_actual = _estado_nombre(reserva, 'estado_reserva')
    if estado_actual == 'Aprobada':
        messages.info(request, 'Esta reserva ya está aprobada.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='reservas')
    if estado_actual == 'Cancelada':
        messages.error(request, 'No se puede aprobar una reserva cancelada.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='reservas')
    if estado_actual != 'Pendiente':
        messages.error(request, 'Solo se pueden aprobar reservas pendientes.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='reservas')
    if reserva_tiene_conflicto_aprobado(
        reserva.zona,
        reserva.fecha_reserva,
        reserva.hora_inicio,
        reserva.hora_fin,
        exclude_pk=reserva.pk,
    ):
        messages.error(
            request,
            'No puedes aprobar esta reserva porque ya hay una reserva aprobada en ese horario.',
        )
        return redirect(f"{request.resolver_match.namespace}:module", slug='reservas')
    estado_aprobada = EstadoReserva.objects.filter(nombre__iexact='Aprobada').first()
    if estado_aprobada is None:
        messages.error(request, 'Falta el estado de reserva "Aprobada" en la base de datos.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='reservas')
    reserva.estado_reserva = estado_aprobada
    reserva.save(update_fields=['estado_reserva', 'fecha_actualizacion'])
    schedule_reservation_approved_email(reserva.pk)
    messages.success(request, 'Reserva aprobada correctamente.')
    return redirect(f"{request.resolver_match.namespace}:module", slug='reservas')


@login_required
@require_POST
def reserva_aprobar_redirect(request, slug, pk):
    _rol, _nombre, role_slug = resolve_schema_role(request.user)
    if not role_slug:
        return HttpResponseForbidden('Sin rol asignado')
    request.resolver_match.namespace = role_slug
    return reserva_aprobar_view(request, slug, pk)


@login_required
@require_POST
@transaction.atomic
def reserva_cancelar_view(request, slug, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug != 'reservas':
        raise Http404
    _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
    if rol_nombre not in ('Administrador', 'Residente'):
        return HttpResponseForbidden('No tienes permiso para cancelar reservas')
    if not allowed(request.user, slug, 'editar'):
        return HttpResponseForbidden('Sin permiso para cancelar reservas')
    reserva = get_object_or_404(Reserva, pk=pk)
    if rol_nombre == 'Residente' and reserva.apartamento_id not in apartamentos_autorizados(request.user):
        return HttpResponseForbidden('No puedes cancelar reservas de otro apartamento')
    estado_actual = _estado_nombre(reserva, 'estado_reserva')
    if estado_actual == 'Cancelada':
        messages.info(request, 'Esta reserva ya está cancelada.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='reservas')
    if estado_actual not in ('Pendiente', 'Aprobada'):
        messages.error(request, 'Solo se pueden cancelar reservas pendientes o aprobadas.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='reservas')
    estado_cancelada = EstadoReserva.objects.filter(nombre__iexact='Cancelada').first()
    if estado_cancelada is None:
        messages.error(request, 'Falta el estado de reserva "Cancelada" en la base de datos.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='reservas')
    reserva.estado_reserva = estado_cancelada
    reserva.save(update_fields=['estado_reserva', 'fecha_actualizacion'])
    if rol_nombre == 'Administrador' and estado_actual == 'Pendiente':
        schedule_reservation_not_confirmed_email(reserva.pk)
    messages.success(request, 'Reserva cancelada correctamente.')
    return redirect(f"{request.resolver_match.namespace}:module", slug='reservas')


@login_required
@require_POST
def reserva_cancelar_redirect(request, slug, pk):
    _rol, _nombre, role_slug = resolve_schema_role(request.user)
    if not role_slug:
        return HttpResponseForbidden('Sin rol asignado')
    request.resolver_match.namespace = role_slug
    return reserva_cancelar_view(request, slug, pk)
