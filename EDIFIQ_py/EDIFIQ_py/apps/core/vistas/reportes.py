from apps.core.vistas.comunes import FILTERS, MODULES, SEARCH, STATUS, allowed, object_key, role_required_view, scoped, visita_estado_display
from django.db.models import Q
from django.http import Http404, HttpResponseForbidden
from apps.core.seguridad.acceso import login_required, resolve_schema_role
from apps.core.consultas.filtros_modulos import apply_recibo_filters, apply_visita_filters
from apps.core.servicios.reportes_pdf import generar_reporte_pdf


@login_required
def reporte_pdf(request, slug):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug not in MODULES:
        raise Http404
    if not allowed(request.user, slug, 'reporte'):
        return HttpResponseForbidden('Sin permiso')
    title, model = MODULES[slug]
    qs = scoped(request.user, slug, model.objects.all())
    q = request.GET.get('q', '').strip()[:100]
    if q:
        cond = Q()
        for field in SEARCH.get(slug, []):
            cond |= Q(**{field + '__icontains': q})
        qs = qs.filter(cond)
    status = request.GET.get('estado', '').strip()[:30]
    if slug == 'visitas':
        qs = apply_visita_filters(request, qs)
    elif slug == 'recibos':
        _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
        qs = apply_recibo_filters(request, qs, rol_nombre)
    elif status and slug in STATUS:
        qs = qs.filter(**{STATUS[slug]: status})
    for field in FILTERS.get(slug, ()):
        raw = request.GET.get(field, '')
        if raw.isdecimal():
            lookup = field if field.endswith('_id') else f'{field}_id'
            qs = qs.filter(**{lookup: int(raw)})

    if slug == 'usuarios':
        qs = qs.select_related('persona', 'rol', 'estado_usuario')
    qs = qs[:2000]
    return generar_reporte_pdf(
        slug,
        title,
        model,
        qs,
        object_key,
        visita_estado_display,
    )
