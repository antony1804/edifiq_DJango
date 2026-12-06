from apps.core.vistas.comunes import MODULES, ROLE_NAMESPACES, allowed, context, get_object_by_key, role_required_view
from django.contrib import messages
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils import timezone
from apps.core.seguridad.acceso import login_required, resolve_schema_role
from apps.core.forms import PaqueteEntregaForm
from apps.core.servicios.notificaciones.paquetes import schedule_package_delivered_email


@login_required
def paquete_entregar_view(request, slug, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug != 'paquetes' or slug not in MODULES:
        raise Http404
    _rol_obj, rol_nombre, _slug_role = resolve_schema_role(request.user)
    if rol_nombre == 'Residente':
        return HttpResponseForbidden('No tienes permiso para entregar paquetes')
    if not allowed(request.user, slug, 'editar'):
        return HttpResponseForbidden('Sin permiso para entregar paquetes')
    obj = get_object_by_key(MODULES[slug][1], pk)
    estado_nombre = getattr(getattr(obj, 'estado_paquete', None), 'nombre', '')
    if request.method == 'GET' and estado_nombre == 'Entregado' and (request.GET.get('modal') == '1'):
        # Si ya está entregado, mostrar igualmente el formulario (solo lectura práctica no requerida) o info; permitimos ver/ajustar no es necesario.
        pass

    modal = request.GET.get('modal') == '1' or request.POST.get('modal') == '1'
    if request.method == 'POST':
        form = PaqueteEntregaForm(request.POST, instance=obj)
        if form.is_valid():
            package = form.save()
            schedule_package_delivered_email(
                package.pk,
                previous_status=estado_nombre,
                current_status=getattr(
                    getattr(package, 'estado_paquete', None),
                    'nombre',
                    '',
                ),
            )
            messages.success(request, 'Paquete marcado como entregado.')
            if modal:
                return redirect(f"{request.resolver_match.namespace}:module", slug=slug)
            return redirect(f"{request.resolver_match.namespace}:module", slug=slug)
    else:
        # precargar entrega ahora si no tiene
        initial = {}
        if not getattr(obj, 'fecha_entrega', None):
            initial['fecha_entrega'] = timezone.localtime(timezone.now()).strftime('%Y-%m-%dT%H:%M')
        form = PaqueteEntregaForm(instance=obj, initial=initial)

    title = 'Entregar paquete'
    if modal:
        status_code = 400 if request.method == 'POST' else 200
        resp = render(request, 'paquetes/entregar_modal.html', {
            **context(request), 'title': title, 'form': form, 'slug': slug, 'obj': obj, 'modal_paquete_entrega': True,
        })
        resp.status_code = status_code
        return resp
    return render(request, 'paquetes/entregar_modal.html', {**context(request), 'title': title, 'form': form, 'slug': slug, 'obj': obj})


@login_required
def paquete_entregar_redirect(request, slug, pk):
    _rol, _nombre, rslug = resolve_schema_role(request.user)
    if not rslug:
        return HttpResponseForbidden('Sin rol asignado')
    ns = getattr(getattr(request, 'resolver_match', None), 'namespace', None)
    if ns not in ROLE_NAMESPACES:
        request.resolver_match.namespace = rslug
    return paquete_entregar_view(request, slug, pk)
