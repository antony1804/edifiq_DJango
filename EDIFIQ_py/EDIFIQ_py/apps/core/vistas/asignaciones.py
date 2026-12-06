from apps.core.vistas.comunes import MODULES, ROLE_NAMESPACES, allowed, context, get_object_by_key, object_key, role_required_view
from django.contrib import messages
from django.db import transaction
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST
from apps.residentes.models import ApartamentoPersona
from apps.core.seguridad.acceso import login_required, resolve_schema_role
from apps.core.forms import ReasignacionResidenteForm


@login_required
@require_POST
def asignacion_salida_view(request, slug, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug != 'residentes_apartamentos' or slug not in MODULES:
        raise Http404
    if not allowed(request.user, slug, 'editar'):
        return HttpResponseForbidden('Sin permiso para registrar salida')
    obj = get_object_by_key(MODULES[slug][1], pk)
    if obj.fecha_salida is None:
        obj.fecha_salida = timezone.localdate()
        obj.save(update_fields=['fecha_salida'])
        messages.success(request, 'Salida registrada correctamente.')
    else:
        messages.info(request, 'Esta asignación ya tenía registrada una fecha de salida.')
    return redirect(f"{request.resolver_match.namespace}:module", slug=slug)


@login_required
@require_POST
def asignacion_salida_redirect(request, slug, pk):
    _rol, _nombre, rslug = resolve_schema_role(request.user)
    if not rslug:
        return HttpResponseForbidden('Sin rol asignado')
    ns = getattr(getattr(request, 'resolver_match', None), 'namespace', None)
    if ns not in ROLE_NAMESPACES:
        request.resolver_match.namespace = rslug
    return asignacion_salida_view(request, slug, pk)


@login_required
@require_http_methods(['GET', 'POST'])
def asignacion_reasignar_view(request, slug, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug != 'residentes_apartamentos' or slug not in MODULES:
        raise Http404
    if not allowed(request.user, slug, 'editar'):
        return HttpResponseForbidden('Sin permiso para reasignar')
    obj = get_object_by_key(MODULES[slug][1], pk)
    if obj.fecha_salida is None:
        messages.info(request, 'Esta asignación ya se encuentra activa.')
        return redirect(f"{request.resolver_match.namespace}:module", slug=slug)

    form = ReasignacionResidenteForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        apartamento = form.cleaned_data['apartamento']
        tipo_residente = form.cleaned_data['tipo_residente']
        fecha_ingreso = form.cleaned_data['fecha_ingreso']
        with transaction.atomic():
            asignacion = ApartamentoPersona.objects.select_for_update().filter(
                apartamento=apartamento,
                persona=obj.persona,
            ).first()
            if asignacion and asignacion.fecha_salida is None:
                form.add_error(
                    'apartamento',
                    'Esta persona ya tiene una asignación activa en ese apartamento.',
                )
            else:
                if asignacion is None:
                    asignacion = ApartamentoPersona(
                        apartamento=apartamento,
                        persona=obj.persona,
                    )
                asignacion.tipo_residente = tipo_residente
                asignacion.fecha_ingreso = fecha_ingreso
                asignacion.fecha_salida = None
                asignacion.save()

        if not form.errors:
            messages.success(request, 'Asignación reasignada correctamente.')
            return redirect(f"{request.resolver_match.namespace}:module", slug=slug)

    modal = request.GET.get('modal') == '1' or request.POST.get('modal') == '1'
    template = (
        'residentes_asignaciones/reasignar_modal.html'
        if modal
        else 'form.html'
    )
    response = render(request, template, {
        **context(request),
        'title': 'Reasignar residente',
        'form': form,
        'slug': slug,
        'editing': True,
        'persona': obj.persona,
        'asignacion_original': obj,
        'asignacion_key': object_key(MODULES[slug][1], obj),
    })
    if request.method == 'POST':
        response.status_code = 400
    return response


@login_required
@require_http_methods(['GET', 'POST'])
def asignacion_reasignar_redirect(request, slug, pk):
    _rol, _nombre, rslug = resolve_schema_role(request.user)
    if not rslug:
        return HttpResponseForbidden('Sin rol asignado')
    ns = getattr(getattr(request, 'resolver_match', None), 'namespace', None)
    if ns not in ROLE_NAMESPACES:
        request.resolver_match.namespace = rslug
    return asignacion_reasignar_view(request, slug, pk)
