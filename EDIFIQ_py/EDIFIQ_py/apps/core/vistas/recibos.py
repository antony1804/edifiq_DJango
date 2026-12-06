from apps.core.vistas.comunes import _estado_nombre, allowed, context, role_required_view
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST
from apps.core.models import EstadoRecibo
from apps.recibos.models import Recibo
from apps.residentes.models import Torre
from apps.core.seguridad.acceso import apartamentos_autorizados, login_required, resolve_schema_role
from apps.core.forms import RecibosMasivosForm, apartamentos_asignados_activos
from apps.core.servicios.notificaciones.correo import schedule_receipt_created_email


@login_required
@require_http_methods(['GET', 'POST'])
@transaction.atomic
def recibos_masivos_view(request):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
    if rol_nombre not in ('Administrador', 'Vigilante'):
        return HttpResponseForbidden('Solo el administrador y el vigilante pueden registrar recibos')
    if not allowed(request.user, 'recibos', 'crear'):
        return HttpResponseForbidden('Sin permiso para registrar recibos')

    form = RecibosMasivosForm(
        request.POST if request.method == 'POST' else None
    )
    if request.method == 'POST' and form.is_valid():
        estado_pendiente = EstadoRecibo.objects.filter(nombre__iexact='Pendiente').first()
        if estado_pendiente is None:
            form.add_error(None, 'Falta el estado de recibo "Pendiente" en la base de datos.')
        else:
            torre = form.cleaned_data['torre']
            Torre.objects.select_for_update().get(pk=torre.pk)
            apartamentos = list(
                apartamentos_asignados_activos()
                .filter(torre=torre)
                .order_by('pk')
            )
            if not apartamentos:
                form.add_error('torre', 'La torre no tiene apartamentos activos asignados.')
            else:
                servicio = form.cleaned_data['tipo_servicio']
                periodo = form.cleaned_data['periodo'].strip()
                ids_apartamentos = [apartamento.pk for apartamento in apartamentos]
                ya_registrados = set(
                    Recibo.objects.filter(
                        tipo_servicio=servicio,
                        periodo=periodo,
                        apartamento_id__in=ids_apartamentos,
                    ).values_list('apartamento_id', flat=True)
                )
                nuevos = [
                    apartamento for apartamento in apartamentos
                    if apartamento.pk not in ya_registrados
                ]
                for apartamento in nuevos:
                    recibo = Recibo.objects.create(
                        tipo_servicio=servicio,
                        periodo=periodo,
                        fecha_emision=form.cleaned_data['fecha_emision'],
                        estado_recibo=estado_pendiente,
                        apartamento=apartamento,
                    )
                    schedule_receipt_created_email(recibo.pk)

                omitidos = len(apartamentos) - len(nuevos)
                if nuevos:
                    messages.success(
                        request,
                        f'Se registraron {len(nuevos)} recibos para {torre.nombre_torre}.',
                    )
                if omitidos:
                    messages.warning(
                        request,
                        f'Se omitieron {omitidos} apartamentos porque ya tenían '
                        'un recibo de ese servicio y periodo.',
                    )
                return redirect(
                    f"{request.resolver_match.namespace}:module",
                    slug='recibos',
                )

    response = render(request, 'recibos/masivo_form_modal.html', {
        **context(request),
        'form': form,
    })
    if request.method == 'POST':
        response.status_code = 400
    return response


@login_required
@require_POST
@transaction.atomic
def recibo_pagar_view(request, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
    if rol_nombre != 'Residente':
        return HttpResponseForbidden('Solo los residentes pueden marcar sus recibos como pagados')

    recibo = get_object_or_404(
        Recibo.objects.select_for_update().select_related('estado_recibo'),
        pk=pk,
    )
    if recibo.apartamento_id not in apartamentos_autorizados(request.user):
        return HttpResponseForbidden('No puedes marcar como pagado un recibo de otro apartamento')
    estado_actual = _estado_nombre(recibo, 'estado_recibo')
    if estado_actual == 'Pagado':
        messages.info(request, 'Este recibo ya estaba marcado como pagado.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='recibos')
    if estado_actual != 'Pendiente':
        messages.error(request, 'El estado actual del recibo no permite marcarlo como pagado.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='recibos')

    estado_pagado = EstadoRecibo.objects.filter(nombre__iexact='Pagado').first()
    if estado_pagado is None:
        messages.error(request, 'Falta el estado de recibo "Pagado" en la base de datos.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='recibos')

    recibo.estado_recibo = estado_pagado
    recibo.fecha_pago = timezone.localdate()
    recibo.save(update_fields=['estado_recibo', 'fecha_pago', 'fecha_actualizacion'])
    messages.success(request, 'Recibo marcado como pagado.')
    return redirect(f"{request.resolver_match.namespace}:module", slug='recibos')
