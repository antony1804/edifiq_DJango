from apps.core.vistas.comunes import ROLE_NAMESPACES
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_POST
from apps.core.seguridad.acceso import login_required, resolve_schema_role
from apps.core.vistas.registros import delete_view
from apps.core.vistas.registros import toggle_estado_view
from apps.core.vistas.apartamentos import apartamento_ver_modal


@login_required
def dashboard_redirect(request):
    _rol, _nombre, slug = resolve_schema_role(request.user)
    if not slug:
        return HttpResponseForbidden('Sin rol asignado')
    return redirect(f'{slug}:dashboard')


@login_required
def module_redirect(request, slug):
    _rol, _nombre, rslug = resolve_schema_role(request.user)
    if not rslug:
        return HttpResponseForbidden('Sin rol asignado')
    url = reverse(f'{rslug}:module', kwargs={'slug': slug})
    if request.META.get('QUERY_STRING'):
        url += '?' + request.META['QUERY_STRING']
    return redirect(url)


@login_required
def create_redirect(request, slug):
    _rol, _nombre, rslug = resolve_schema_role(request.user)
    if not rslug:
        return HttpResponseForbidden('Sin rol asignado')
    url = reverse(f'{rslug}:create', kwargs={'slug': slug})
    if request.META.get('QUERY_STRING'):
        url += '?' + request.META['QUERY_STRING']
    return redirect(url)


@login_required
def edit_redirect(request, slug, pk):
    _rol, _nombre, rslug = resolve_schema_role(request.user)
    if not rslug:
        return HttpResponseForbidden('Sin rol asignado')
    return redirect(f'{rslug}:edit', slug=slug, pk=pk)


@login_required
@require_POST
def delete_redirect(request, slug, pk):
    _rol, _nombre, rslug = resolve_schema_role(request.user)
    if not rslug:
        return HttpResponseForbidden('Sin rol asignado')
    ns = getattr(getattr(request, 'resolver_match', None), 'namespace', None)
    if ns not in ROLE_NAMESPACES:
        request.resolver_match.namespace = rslug
    return delete_view(request, slug, pk)


@login_required
@require_POST
def toggle_estado_redirect(request, slug, pk):
    _rol, _nombre, rslug = resolve_schema_role(request.user)
    if not rslug:
        return HttpResponseForbidden('Sin rol asignado')
    ns = getattr(getattr(request, 'resolver_match', None), 'namespace', None)
    if ns not in ROLE_NAMESPACES:
        request.resolver_match.namespace = rslug
    return toggle_estado_view(request, slug, pk)


@login_required
def reporte_redirect(request, slug):
    _rol, _nombre, rslug = resolve_schema_role(request.user)
    if not rslug:
        return HttpResponseForbidden('Sin rol asignado')
    url = reverse(f'{rslug}:reporte_pdf', kwargs={'slug': slug})
    if request.META.get('QUERY_STRING'):
        url += '?' + request.META['QUERY_STRING']
    return redirect(url)


@login_required
def apartamento_detalle_redirect(request, pk):
    _rol, _nombre, rslug = resolve_schema_role(request.user)
    if not rslug:
        return HttpResponseForbidden('Sin rol asignado')
    return redirect(f'{rslug}:apartamento_detalle', pk=pk)


@login_required
def apartamento_ver_modal_redirect(request, pk):
    _rol, _nombre, rslug = resolve_schema_role(request.user)
    if not rslug:
        return HttpResponseForbidden('Sin rol asignado')
    ns = getattr(getattr(request, 'resolver_match', None), 'namespace', None)
    if ns not in ROLE_NAMESPACES:
        request.resolver_match.namespace = rslug
    return apartamento_ver_modal(request, pk)
