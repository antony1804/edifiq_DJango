from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.core.seguridad.acceso import resolve_schema_role
from apps.core.views import context as core_context

from apps.recuperacion.servicios.notificaciones_correo import schedule_temporary_password_email
from .forms import SolicitudRecuperacionForm
from apps.recuperacion.models import SolicitudRecuperacion
from apps.recuperacion.servicios.contrasenas import generar_contrasena_para_solicitud


def solicitar_recuperacion(request):
    if getattr(request.user, 'is_authenticated', False):
        return redirect('perfil')

    form = SolicitudRecuperacionForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.guardar_solicitud()
        messages.success(
            request,
            'Tu solicitud fue enviada. Pronto se pondrán en contacto contigo.',
        )
        return redirect('recuperar_contrasena')
    return render(
        request,
        'usuarios/recuperar_contrasena.html',
        {'form': form},
    )


def _administrador_requerido(request):
    if not getattr(request.user, 'is_authenticated', False):
        return redirect('login')
    if request.session.get('_schema_temp_password_expires_at'):
        return redirect('perfil')
    _role, role_name, role_slug = resolve_schema_role(request.user)
    if role_name != 'Administrador' or role_slug != 'administrador':
        return HttpResponseForbidden('Solo el administrador puede gestionar solicitudes.')
    return None


def solicitudes_recuperacion(request):
    denied = _administrador_requerido(request)
    if denied:
        return denied
    solicitudes = SolicitudRecuperacion.objects.all()[:500]
    return render(
        request,
        'usuarios/recuperacion_admin.html',
        {**core_context(request), 'solicitudes': solicitudes},
    )


@require_POST
def eliminar_solicitud_recuperacion(request, solicitud_id):
    denied = _administrador_requerido(request)
    if denied:
        return denied
    solicitud = get_object_or_404(SolicitudRecuperacion, pk=solicitud_id)
    solicitud.delete()
    messages.success(request, 'Solicitud de recuperación eliminada.')
    return redirect('administrador:solicitudes_recuperacion')


@require_POST
@transaction.atomic
def generar_contrasena_recuperacion(request, solicitud_id):
    denied = _administrador_requerido(request)
    if denied:
        return denied
    solicitud = get_object_or_404(
        SolicitudRecuperacion.objects.select_for_update(),
        pk=solicitud_id,
    )
    try:
        usuario, temporary_password, expires_at = (
            generar_contrasena_para_solicitud(solicitud)
        )
    except ValueError as error:
        messages.error(request, str(error))
        return redirect('administrador:solicitudes_recuperacion')

    schedule_temporary_password_email(
        request_id=solicitud.pk,
        recipient=solicitud.correo,
        username=usuario.username,
        temporary_password=temporary_password,
        expires_at=expires_at,
    )
    messages.success(
        request,
        f'Se generó una contraseña temporal y se envió a {solicitud.correo}. '
        'Vencerá en 24 horas.',
    )
    return redirect('administrador:solicitudes_recuperacion')
