from apps.core.vistas.comunes import _estado_nombre, role_required_view
from django.contrib import messages
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.core.models import EstadoVisita
from apps.visitas.models import Visita
from apps.core.seguridad.acceso import apartamentos_autorizados, login_required, resolve_schema_role


@login_required
@require_POST
def visita_autorizar_view(request, slug, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug != 'visitas':
        raise Http404
    _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
    if rol_nombre != 'Residente':
        return HttpResponseForbidden('Solo un residente puede autorizar esta visita')
    visita = get_object_or_404(Visita, pk=pk)
    if visita.apartamento_id not in apartamentos_autorizados(request.user):
        return HttpResponseForbidden('No puedes autorizar visitas de otro apartamento')
    estado = _estado_nombre(visita, 'estado_visita')
    if estado in ('Finalizada', 'Cancelada') or visita.fecha_salida:
        messages.error(request, 'Esta visita ya no se puede autorizar.')
    elif visita.autorizada:
        messages.info(request, 'La visita ya está autorizada.')
    else:
        visita.autorizada = True
        visita.save(update_fields=['autorizada', 'fecha_actualizacion'])
        messages.success(request, 'Visita autorizada correctamente.')
    return redirect(f"{request.resolver_match.namespace}:module", slug='visitas')


@login_required
@require_POST
def visita_autorizar_redirect(request, slug, pk):
    _rol, _nombre, role_slug = resolve_schema_role(request.user)
    if not role_slug:
        return HttpResponseForbidden('Sin rol asignado')
    request.resolver_match.namespace = role_slug
    return visita_autorizar_view(request, slug, pk)


@login_required
@require_POST
def visita_finalizar_view(request, slug, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug != 'visitas':
        raise Http404
    _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
    if rol_nombre not in ('Administrador', 'Vigilante'):
        return HttpResponseForbidden('Solo administrador o vigilante puede finalizar visitas')
    visita = get_object_or_404(Visita, pk=pk)
    estado_actual = _estado_nombre(visita, 'estado_visita')
    if estado_actual in ('Finalizada', 'Cancelada') or visita.fecha_salida:
        messages.info(request, 'Esta visita ya está finalizada o cancelada.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='visitas')
    if not visita.autorizada and estado_actual != 'Ingresó':
        messages.error(request, 'El residente debe autorizar la visita antes de finalizarla.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='visitas')
    estado_finalizada = EstadoVisita.objects.filter(nombre__iexact='Finalizada').first()
    if estado_finalizada is None:
        messages.error(request, 'Falta el estado de visita "Finalizada" en la base de datos.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='visitas')
    visita.fecha_salida = timezone.now()
    visita.estado_visita = estado_finalizada
    visita.save(update_fields=['fecha_salida', 'estado_visita', 'fecha_actualizacion'])
    messages.success(request, 'Visita finalizada; se registró la fecha y hora de salida.')
    return redirect(f"{request.resolver_match.namespace}:module", slug='visitas')


@login_required
@require_POST
def visita_finalizar_redirect(request, slug, pk):
    _rol, _nombre, role_slug = resolve_schema_role(request.user)
    if not role_slug:
        return HttpResponseForbidden('Sin rol asignado')
    request.resolver_match.namespace = role_slug
    return visita_finalizar_view(request, slug, pk)


@login_required
@require_POST
def visita_cancelar_view(request, slug, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug != 'visitas':
        raise Http404
    _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
    if rol_nombre not in ('Administrador', 'Vigilante', 'Residente'):
        return HttpResponseForbidden('No tienes permiso para cancelar visitas')
    visita = get_object_or_404(Visita, pk=pk)
    if rol_nombre == 'Residente' and visita.apartamento_id not in apartamentos_autorizados(request.user):
        return HttpResponseForbidden('No puedes cancelar visitas de otro apartamento')
    estado_actual = _estado_nombre(visita, 'estado_visita')
    if estado_actual == 'Cancelada':
        messages.info(request, 'Esta visita ya está cancelada.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='visitas')
    if estado_actual == 'Finalizada' or visita.fecha_salida:
        messages.error(request, 'No se puede cancelar una visita finalizada.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='visitas')
    estado_cancelada = EstadoVisita.objects.filter(nombre__iexact='Cancelada').first()
    if estado_cancelada is None:
        messages.error(request, 'Falta el estado de visita "Cancelada" en la base de datos.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='visitas')
    visita.estado_visita = estado_cancelada
    visita.save(update_fields=['estado_visita', 'fecha_actualizacion'])
    messages.success(request, 'Visita cancelada correctamente.')
    return redirect(f"{request.resolver_match.namespace}:module", slug='visitas')


@login_required
@require_POST
def visita_cancelar_redirect(request, slug, pk):
    _rol, _nombre, role_slug = resolve_schema_role(request.user)
    if not role_slug:
        return HttpResponseForbidden('Sin rol asignado')
    request.resolver_match.namespace = role_slug
    return visita_cancelar_view(request, slug, pk)
