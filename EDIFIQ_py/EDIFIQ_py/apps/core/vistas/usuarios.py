from apps.core.vistas.comunes import role_required_view
from django.contrib import messages
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from apps.core.models import EstadoUsuario, Usuario as UsuarioEsquema
from apps.core.seguridad.acceso import login_required, resolve_schema_role
from apps.core.servicios.notificaciones.correo import schedule_user_validated_email
from apps.core.seguridad.constantes_usuarios import PENDING_USER_STATUS


@login_required
@require_POST
def usuario_validar_view(request, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
    if rol_nombre != 'Administrador':
        return HttpResponseForbidden('Solo el administrador puede validar usuarios')

    usuario = get_object_or_404(
        UsuarioEsquema.objects.select_related('estado_usuario'),
        pk=pk,
    )
    if (getattr(usuario.estado_usuario, 'nombre', '') or '').strip().casefold() != PENDING_USER_STATUS.casefold():
        messages.error(request, 'Esta cuenta ya no está pendiente de validación.')
        return redirect(
            f"{request.resolver_match.namespace}:module",
            slug='usuarios',
        )
    estado_activo = EstadoUsuario.objects.filter(nombre__iexact='Activo').first()
    if estado_activo is None:
        messages.error(request, 'Falta el estado de usuario "Activo" en la base de datos.')
        return redirect(
            f"{request.resolver_match.namespace}:module",
            slug='usuarios',
        )
    usuario.estado_usuario = estado_activo
    usuario.save(update_fields=['estado_usuario', 'fecha_actualizacion'])
    schedule_user_validated_email(usuario.pk)
    messages.success(request, f'La cuenta "{usuario.username}" quedó validada y ya puede iniciar sesión.')
    return redirect(
        f"{request.resolver_match.namespace}:module",
        slug='usuarios',
    )


@login_required
@require_POST
def usuarios_validar_todos_view(request):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
    if rol_nombre != 'Administrador':
        return HttpResponseForbidden('Solo el administrador puede validar usuarios')

    estado_activo = EstadoUsuario.objects.filter(nombre__iexact='Activo').first()
    if estado_activo is None:
        messages.error(request, 'Falta el estado de usuario "Activo" en la base de datos.')
        return redirect(
            f"{request.resolver_match.namespace}:module",
            slug='usuarios',
        )

    with transaction.atomic():
        usuarios_pendientes = list(
            UsuarioEsquema.objects.select_for_update().filter(
                estado_usuario__nombre__iexact=PENDING_USER_STATUS,
            )
        )
        for usuario in usuarios_pendientes:
            usuario.estado_usuario = estado_activo
            usuario.save(update_fields=['estado_usuario', 'fecha_actualizacion'])
            schedule_user_validated_email(usuario.pk)

    if usuarios_pendientes:
        messages.success(
            request,
            f'Se validaron {len(usuarios_pendientes)} usuarios pendientes.',
        )
    else:
        messages.info(request, 'No hay cuentas pendientes de validación.')
    return redirect(
        f"{request.resolver_match.namespace}:module",
        slug='usuarios',
    )


@login_required
@require_POST
def usuario_bloquear_view(request, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
    if rol_nombre != 'Administrador':
        return HttpResponseForbidden('Solo el administrador puede bloquear usuarios')

    usuario = get_object_or_404(
        UsuarioEsquema.objects.select_related('estado_usuario'),
        pk=pk,
    )
    if (getattr(usuario.estado_usuario, 'nombre', '') or '').strip().casefold() != PENDING_USER_STATUS.casefold():
        messages.error(request, 'Solo se pueden bloquear cuentas pendientes de validación.')
        return redirect(
            f"{request.resolver_match.namespace}:module",
            slug='usuarios',
        )
    username = usuario.username
    try:
        usuario.delete()
    except ProtectedError:
        messages.error(request, 'No se pudo eliminar la cuenta porque tiene registros relacionados.')
    else:
        messages.success(
            request,
            f'La cuenta "{username}" fue bloqueada y eliminada. El registro de Persona se conservó.',
        )
    return redirect(
        f"{request.resolver_match.namespace}:module",
        slug='usuarios',
    )
