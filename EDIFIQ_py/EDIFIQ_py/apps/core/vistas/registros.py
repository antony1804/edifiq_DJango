from apps.core.vistas.comunes import MODULES, allowed, get_object_by_key, role_required_view
from django.contrib import messages
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import redirect
from django.views.decorators.http import require_POST
from apps.core.seguridad.acceso import apartamentos_autorizados, login_required, resolve_schema_role
import logging
logger = logging.getLogger(__name__)


@login_required
@require_POST
def delete_view(request, slug, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug not in MODULES:
        raise Http404
    if slug == 'personas':
        messages.error(request, 'Las personas no se eliminan; desactívalas desde la edición o con el botón de estado para conservar el historial.')
        return redirect(f"{request.resolver_match.namespace}:module", slug=slug)
    _rol_obj, rol_nombre, _slug_role = resolve_schema_role(request.user)
    if slug == 'recibos' and rol_nombre not in ('Administrador', 'Vigilante'):
        return HttpResponseForbidden('Solo el administrador y el vigilante pueden eliminar recibos')
    if slug == 'paquetes' and rol_nombre == 'Residente':
        return HttpResponseForbidden('No puedes eliminar paquetes')
    if slug == 'reservas' and rol_nombre == 'Residente':
        return HttpResponseForbidden('Los residentes pueden cancelar sus reservas, pero no eliminarlas')
    if not allowed(request.user, slug, 'eliminar'):
        return HttpResponseForbidden('Sin permiso')
    obj = get_object_by_key(MODULES[slug][1], pk)
    if slug == 'usuarios' and obj.pk == getattr(request.user, 'pk', None):
        return HttpResponseForbidden('No puedes eliminar tu propia cuenta')
    if slug == 'residentes' and rol_nombre == 'Residente':
        if obj.apartamento_id not in apartamentos_autorizados(request.user):
            return HttpResponseForbidden('No puedes eliminar vínculos de otro apartamento')
        if getattr(getattr(obj, 'tipo_residente', None), 'nombre', '').lower() != 'familiar':
            return HttpResponseForbidden('Solo puedes eliminar vínculos de familiares')
    if slug == 'visitas' and rol_nombre == 'Residente':
        if obj.apartamento_id not in apartamentos_autorizados(request.user):
            return HttpResponseForbidden('No puedes eliminar visitas de otro apartamento')
    comprobante_path = obj.comprobante if slug == 'recibos' else None
    try:
        if slug == 'torres':
            from apps.residentes.models import Apartamento

            with transaction.atomic():
                Apartamento.objects.filter(torre=obj).delete()
                obj.delete()
        else:
            obj.delete()
    except ProtectedError:
        if slug == 'torres':
            messages.error(
                request,
                'No se puede eliminar la torre y sus apartamentos porque hay '
                'registros relacionados que deben conservarse.',
            )
        else:
            messages.error(request, 'No se puede eliminar: existen registros relacionados.')
    else:
        if comprobante_path:
            try:
                default_storage.delete(comprobante_path)
            except OSError:
                logger.exception('No se pudo borrar el comprobante del recibo %s', pk)
                messages.warning(request, 'Recibo eliminado, pero no se pudo borrar el archivo del comprobante.')
            else:
                messages.success(request, 'Recibo eliminado')
        else:
            messages.success(request, 'Registro eliminado')
    return redirect(f"{request.resolver_match.namespace}:module", slug=slug)


@login_required
@require_POST
def toggle_estado_view(request, slug, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug != 'personas' or slug not in MODULES:
        raise Http404
    if not allowed(request.user, slug, 'editar'):
        return HttpResponseForbidden('Sin permiso')
    obj = get_object_by_key(MODULES[slug][1], pk)
    obj.activo = not bool(getattr(obj, 'activo', False))
    obj.save(update_fields=['activo', 'fecha_actualizacion'] if hasattr(obj, 'fecha_actualizacion') else ['activo'])
    if obj.activo:
        messages.success(request, f'Persona "{obj}" activada correctamente.')
    else:
        messages.success(request, f'Persona "{obj}" desactivada correctamente.')
    return redirect(f"{request.resolver_match.namespace}:module", slug=slug)
