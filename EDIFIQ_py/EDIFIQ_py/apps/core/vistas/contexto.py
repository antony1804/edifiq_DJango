from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.urls import reverse
from urllib.parse import urlencode
from apps.core.seguridad.acceso import apartamentos_autorizados, can_module, resolve_schema_role
from apps.core.vistas.catalogos import FILTERS, MODULES, RELATED, ROLE_NAMESPACES
from apps.core.vistas.objetos import get_object_by_key, is_composite_model, object_key, visita_estado_display


def request_ns(request):
    ns = getattr(getattr(request, 'resolver_match', None), 'namespace', None)
    if ns in ROLE_NAMESPACES:
        return ns
    _rol, _nombre, slug = resolve_schema_role(request.user)
    return slug


def rurl(request, name, *args, **kwargs):
    ns = request_ns(request)
    if ns:
        return reverse(f'{ns}:{name}', args=args, kwargs=kwargs)
    return reverse(name, args=args, kwargs=kwargs)


def role(user):
    """Nombre de rol del esquema (o 'Sin rol')."""
    _rol, nombre, _slug = resolve_schema_role(user)
    return nombre or 'Sin rol'


def deny_no_role_or_no_perms(user):
    """Denegar acceso si el usuario no tiene un rol resoluble."""
    _rol, _nombre, slug = resolve_schema_role(user)
    if not slug:
        return HttpResponseForbidden('Sin rol asignado')
    return None


def allowed(user, slug, action='ver'):
    return can_module(user, slug, action)


def scoped(user, slug, qs):
    _rol, rol_nombre, _slug = resolve_schema_role(user)
    if rol_nombre != 'Residente':
        return qs
    ids = apartamentos_autorizados(user)
    if not ids:
        return qs.none()
    if slug == 'apartamentos':
        return qs.filter(pk__in=ids)
    if slug in ('residentes', 'visitas', 'paquetes', 'recibos', 'reservas'):
        return qs.filter(apartamento_id__in=ids)
    return qs.none()


def context(request):
    _rol, nombre, slug = resolve_schema_role(request.user)
    nav = []
    if slug:
        for s, (t, _m) in MODULES.items():
            if allowed(request.user, s, 'ver'):
                label = 'Mi apartamento' if s == 'apartamentos' and nombre == 'Residente' else t
                if s == 'residentes' and nombre == 'Residente':
                    label = 'Familiares'
                nav.append((s, label))
    ns = request_ns(request) or slug
    return {'role': nombre or 'Sin rol', 'role_ns': ns, 'navigation': nav}


def related_links(user, slug, obj, request):
    links = []
    if slug == 'personas':
        for target, label, field in RELATED.get(slug, []):
            if allowed(user, target, 'ver'):
                value = obj.pk
                links.append({'label': label, 'url': rurl(request, 'module', slug=target) + '?' + urlencode({field: value})})
        return links
    if slug in ('torres', 'apartamentos', 'zonas'):
        for target, label, field in RELATED.get(slug, []):
            if allowed(user, target, 'ver'):
                links.append({'label': label, 'url': rurl(request, 'module', slug=target) + '?' + urlencode({field: obj.pk})})
        return links
    if slug == 'usuarios':
        persona_id = getattr(obj, 'persona_id', None)
        if persona_id and allowed(user, 'personas', 'ver'):
            links.append({'label': 'Persona', 'url': rurl(request, 'module', slug='personas') + '?' + urlencode({'pk': persona_id})})
        return links
    for target, label, field in RELATED.get(slug, []):
        if not allowed(user, target, 'ver'):
            continue
        value = getattr(obj, field + '_id', None)
        if value is None:
            continue
        if target == 'apartamentos':
            url = rurl(request, 'apartamento_detalle', pk=value)
        elif target == 'personas':
            url = rurl(request, 'module', slug=target) + '?' + urlencode({'pk': value})
        elif target in FILTERS and field in FILTERS[target]:
            url = rurl(request, 'module', slug=target) + '?' + urlencode({field: value})
        else:
            continue
        links.append({'label': label, 'url': url})
    return links


def role_required_view(request, expected_role_slug):
    """Verifica namespace/rol esperado; el acceso requiere solo rol (sin rol_permiso)."""
    if not request.user.is_authenticated:
        return redirect('login')
    denied = deny_no_role_or_no_perms(request.user)
    if denied:
        return denied
    _rol, _nombre, slug = resolve_schema_role(request.user)
    if slug != expected_role_slug:
        if slug:
            return redirect(f'{slug}:dashboard')
        return HttpResponseForbidden('Sin rol asignado')
    return None
