from apps.core.vistas.comunes import context
from django.contrib import messages
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from apps.core.models import Usuario as UsuarioEsquema
from apps.core.seguridad.autenticacion_esquema import check_schema_password, login_schema_user, logout_schema_user
from apps.recuperacion.models import SolicitudRecuperacion
from apps.recuperacion.servicios.contrasenas import solicitud_temporal_vigente
from apps.core.seguridad.acceso import login_required, resolve_schema_role
from apps.core.forms import LoginForm, PerfilCuentaForm
from apps.core.seguridad.constantes_usuarios import PENDING_USER_STATUS


def home_view(request):
    if request.method == 'POST':
        return login_view(request)
    return render(request, 'landing.html')


def login_view(request):
    if getattr(request.user, 'is_authenticated', False):
        if request.session.get('_schema_temp_password_expires_at'):
            return redirect('perfil')
        _rol, _nombre, slug = resolve_schema_role(request.user)
        if slug:
            return redirect(f'{slug}:dashboard')
        return render(request, 'core/no_role.html', {**context(request), 'message': 'Tu cuenta no tiene un rol asignado.'}, status=403)
    if request.session.pop('_schema_temp_password_expired_notice', False):
        messages.error(
            request,
            'La contraseña temporal venció. Envía una nueva solicitud de recuperación.',
        )
    if request.session.pop('_schema_temp_password_reset_notice', False):
        messages.info(
            request,
            'La contraseña de tu cuenta fue restablecida. Inicia sesión con la contraseña temporal recibida.',
        )
    login_form = LoginForm(request.POST or None)
    if request.method == 'POST':
        if login_form.is_valid():
            username = login_form.cleaned_data['username'].strip()
            password = login_form.cleaned_data['password']
        else:
            username = ''
            password = ''
        user = None
        if username:
            try:
                user = UsuarioEsquema.objects.select_related('rol', 'estado_usuario', 'persona').get(username__iexact=username)
            except UsuarioEsquema.DoesNotExist:
                user = None
        if user and check_schema_password(password, getattr(user, 'password', '')):
            estado_nombre = (getattr(getattr(user, 'estado_usuario', None), 'nombre', '') or '').strip().lower()
            persona_activa = bool(getattr(getattr(user, 'persona', None), 'activo', False))
            if estado_nombre == PENDING_USER_STATUS.casefold():
                messages.info(request, 'Tu cuenta será validada por el administrador dentro de poco. Podrás iniciar sesión cuando sea aprobada.')
            elif estado_nombre and estado_nombre not in ('activo', 'active', '1', 'habilitado'):
                messages.error(request, 'Tu usuario no está activo. Contacta al administrador.')
            elif not persona_activa:
                messages.error(request, 'La persona asociada a este usuario está inactiva. Contacta al administrador.')
            elif not getattr(user, 'rol_id', None):
                messages.error(request, 'No tienes rol asignado. Contacta al administrador.')
            else:
                login_schema_user(request, user)
                recovery = solicitud_temporal_vigente(user.pk)
                if recovery:
                    if timezone.now() >= recovery.contrasena_expira:
                        logout_schema_user(request)
                        messages.error(
                            request,
                            'La contraseña temporal venció. Envía una nueva solicitud de recuperación.',
                        )
                        return render(request, 'usuarios/login.html')
                    request.session['_schema_temp_password_expires_at'] = (
                        recovery.contrasena_expira.isoformat()
                    )
                    request.session['_schema_temp_recovery_id'] = recovery.pk
                    messages.info(
                        request,
                        'Usas una contraseña temporal. Cámbiala ahora para continuar.',
                    )
                    return redirect('perfil')
                _rol, _nombre, slug = resolve_schema_role(request.user)
                if slug:
                    return redirect(f'{slug}:dashboard')
                logout_schema_user(request)
                messages.error(request, 'No tienes rol asignado. Contacta al administrador.')
        else:
            messages.error(request, 'Usuario o contraseña incorrectos')
    return render(request, 'usuarios/login.html', {'login_form': login_form})


def logout_view(request):
    logout_schema_user(request)
    return redirect('login')


@login_required
def perfil_view(request):
    usuario = request.user.usuario_esquema
    force_password_change = bool(
        request.session.get('_schema_temp_password_expires_at')
    )
    form = PerfilCuentaForm(
        request.POST or None,
        usuario=usuario,
        force_password_change=force_password_change,
    )
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            form.save()
            if force_password_change:
                recovery_id = request.session.get('_schema_temp_recovery_id')
                if recovery_id:
                    SolicitudRecuperacion.objects.filter(
                        pk=recovery_id,
                        usuario_id=usuario.pk,
                        completada_en__isnull=True,
                    ).update(completada_en=timezone.now())
                request.session.pop('_schema_temp_password_expires_at', None)
                request.session.pop('_schema_temp_recovery_id', None)
        messages.success(request, 'Tu perfil se actualizó correctamente.')
        return redirect('perfil')

    personal_fields = [form[name] for name in (
        'tipo_documento',
        'numero_documento',
        'nombres',
        'apellidos',
        'telefono',
        'correo',
    )]
    security_fields = [form[name] for name in (
        'current_password',
        'new_password',
        'confirm_new_password',
    )]
    return render(request, 'perfil.html', {
        **context(request),
        'form': form,
        'personal_fields': personal_fields,
        'security_fields': security_fields,
        'usuario': usuario,
        'force_password_change': force_password_change,
    })
