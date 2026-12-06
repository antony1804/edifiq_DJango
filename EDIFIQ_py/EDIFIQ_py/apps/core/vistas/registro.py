from django.contrib import messages
from django.db import DatabaseError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.core.models import EstadoUsuario, Rol, Usuario as UsuarioEsquema
from apps.core.seguridad.autenticacion_esquema import set_schema_password
from apps.usuarios.forms import RegistroCuentaForm, RegistroPersonaForm

from apps.core.seguridad.acceso import has_any_permission, resolve_schema_role
from apps.core.seguridad.constantes_usuarios import PENDING_USER_STATUS

REGISTRATION_PERSON_SESSION_KEY = 'registro_persona_data'


def _persona_preview(persona_data):
    if not persona_data:
        return None
    return {
        'nombres': persona_data.get('nombres', ''),
        'apellidos': persona_data.get('apellidos', ''),
        'numero_documento': persona_data.get('numero_documento', ''),
    }


def _persona_initial(persona_data):
    if not persona_data:
        return None
    return {
        'tipo_documento': persona_data.get('tipo_documento'),
        'numero_documento': persona_data.get('numero_documento', ''),
        'nombres': persona_data.get('nombres', ''),
        'apellidos': persona_data.get('apellidos', ''),
        'telefono': persona_data.get('telefono', ''),
        'correo': persona_data.get('correo', ''),
    }


def _guardar_datos_persona(request):
    form = RegistroPersonaForm(request.POST)
    if not form.is_valid():
        return render(
            request,
            'usuarios/registro.html',
            {'form': form, 'step': 1, 'persona': None},
        )

    cleaned = form.cleaned_data
    request.session[REGISTRATION_PERSON_SESSION_KEY] = {
        'tipo_documento': cleaned['tipo_documento'].pk,
        'numero_documento': cleaned['numero_documento'],
        'nombres': cleaned['nombres'],
        'apellidos': cleaned['apellidos'],
        'telefono': cleaned.get('telefono') or '',
        'correo': cleaned.get('correo') or '',
    }
    messages.success(
        request,
        'Datos validados. Completa la creación de tu cuenta para finalizar el registro.',
    )
    return redirect(f"{reverse('registro')}?paso=2")


def _crear_cuenta(cuenta_form, persona_form):
    username = cuenta_form.cleaned_data['username']
    password = cuenta_form.cleaned_data['password1']

    with transaction.atomic():
        rol_residente = Rol.objects.filter(nombre__iexact='Residente').first()
        estado_pendiente = EstadoUsuario.objects.filter(
            nombre__iexact=PENDING_USER_STATUS
        ).first()
        if not rol_residente:
            raise ValueError('Falta el rol "Residente" en la base de datos.')
        if not estado_pendiente:
            raise ValueError(
                f'Falta el estado "{PENDING_USER_STATUS}" en la base de datos. '
                'Configura el estado antes de habilitar el registro público.'
            )

        persona = persona_form.save(commit=False)
        persona.activo = True
        persona.save()
        UsuarioEsquema.objects.create(
            username=username,
            password=set_schema_password(password),
            estado_usuario=estado_pendiente,
            persona=persona,
            rol=rol_residente,
        )


def registrar_usuario(request):
    """Registra primero la Persona y luego crea su cuenta de acceso."""
    if getattr(request.user, 'is_authenticated', False):
        _, _, slug = resolve_schema_role(request.user)
        if slug and has_any_permission(request.user):
            return redirect(f'{slug}:dashboard')
        return redirect('login')

    step = request.GET.get('paso') or request.POST.get('step') or '1'
    if step not in ('1', '2'):
        step = '1'

    persona_data = request.session.get(REGISTRATION_PERSON_SESSION_KEY) or {}
    if step == '2' and not persona_data:
        step = '1'

    persona_preview = _persona_preview(persona_data)
    if request.method == 'POST':
        guardar_persona = (
            request.POST.get('action') == 'guardar_persona'
            or (step == '1' and 'password1' not in request.POST)
        )
        if guardar_persona:
            return _guardar_datos_persona(request)

        crear_cuenta = request.POST.get('action') == 'crear_cuenta' or step == '2'
        if crear_cuenta:
            if not persona_data:
                messages.error(request, 'Primero debes completar los datos de la persona.')
                return redirect('registro')

            cuenta_form = RegistroCuentaForm(request.POST)
            persona_form = RegistroPersonaForm(data=persona_data)
            persona_ok = persona_form.is_valid()
            cuenta_ok = cuenta_form.is_valid()
            if cuenta_ok and persona_ok:
                try:
                    _crear_cuenta(cuenta_form, persona_form)
                except ValueError as exc:
                    cuenta_form.add_error(None, str(exc))
                except DatabaseError:
                    cuenta_form.add_error(
                        None,
                        'No fue posible completar el registro. '
                        'Verifica los datos e intenta nuevamente.',
                    )
                else:
                    request.session.pop(REGISTRATION_PERSON_SESSION_KEY, None)
                    messages.success(
                        request,
                        'Tu cuenta fue creada y será validada por el administrador '
                        'dentro de poco. Podrás iniciar sesión cuando sea aprobada.',
                    )
                    return redirect('login')

            if not persona_ok:
                request.session[REGISTRATION_PERSON_SESSION_KEY] = persona_data
                messages.error(
                    request,
                    'Revisa los datos de la persona antes de finalizar el registro.',
                )
            return render(
                request,
                'usuarios/registro.html',
                {'form': cuenta_form, 'step': 2, 'persona': persona_preview},
            )

    if step == '2':
        return render(
            request,
            'usuarios/registro.html',
            {'form': RegistroCuentaForm(), 'step': 2, 'persona': persona_preview},
        )

    form = RegistroPersonaForm(initial=_persona_initial(persona_data))
    return render(
        request,
        'usuarios/registro.html',
        {'form': form, 'step': 1, 'persona': None},
    )
