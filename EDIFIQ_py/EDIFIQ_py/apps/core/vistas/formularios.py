from apps.core.vistas.comunes import MODULES, allowed, context, get_object_by_key, role_required_view
from django.contrib import messages
from django.db import transaction
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from apps.core.models import TipoResidente
from apps.personas.models import Persona
from apps.residentes.models import Apartamento, ApartamentoPersona
from apps.core.seguridad.acceso import apartamentos_autorizados, login_required, resolve_schema_role
from apps.core.forms import FamiliarForm
from apps.core.seguridad.constantes_usuarios import PENDING_USER_STATUS
from apps.core.vistas.guardar import save_form


@transaction.atomic
def familiar_form_view(request, instance=None):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    _rol, rol_nombre, _slug_role = resolve_schema_role(request.user)
    if rol_nombre != 'Residente':
        return HttpResponseForbidden('Este formulario es exclusivo para residentes')
    action = 'editar' if instance else 'crear'
    if not allowed(request.user, 'residentes', action):
        return HttpResponseForbidden('Sin permiso para gestionar familiares')

    apartment_ids = apartamentos_autorizados(request.user)
    if not apartment_ids:
        return HttpResponseForbidden('No tienes un apartamento autorizado')
    if instance and (
        instance.apartamento_id not in apartment_ids
        or getattr(getattr(instance, 'tipo_residente', None), 'nombre', '').lower() != 'familiar'
        or instance.fecha_salida is not None
    ):
        return HttpResponseForbidden('No puedes modificar este vínculo familiar')

    form = FamiliarForm(
        request.POST or None,
        apartment_ids=apartment_ids,
        instance=instance,
    )
    modal = request.GET.get('modal') == '1' or request.POST.get('modal') == '1'
    title = 'Editar familiar' if instance else 'Registrar familiar'
    if request.method == 'POST' and form.is_valid():
        tipo_familiar = TipoResidente.objects.filter(nombre__iexact='Familiar').first()
        if tipo_familiar is None:
            form.add_error(None, 'Falta el tipo de residente "Familiar" en la base de datos.')
        else:
            data = form.cleaned_data
            persona = instance.persona if instance else Persona.objects.filter(
                tipo_documento=data['tipo_documento'],
                numero_documento=data['numero_documento'],
            ).first()
            apartamento = (
                data.get('apartamento')
                if 'apartamento' in form.fields
                else (instance.apartamento if instance else get_object_or_404(Apartamento, pk=apartment_ids[0]))
            )
            duplicate_link = (
                ApartamentoPersona.objects.filter(apartamento=apartamento, persona=persona).exists()
                if persona and instance is None
                else False
            )
            if duplicate_link:
                form.add_error(None, 'Esta persona ya está vinculada a ese apartamento.')
            else:
                if persona is None:
                    persona = Persona()
                persona.tipo_documento = data['tipo_documento']
                persona.numero_documento = data['numero_documento']
                persona.nombres = data['nombres']
                persona.apellidos = data['apellidos']
                persona.telefono = data['telefono']
                persona.correo = data['correo']
                persona.save()
                if instance is None:
                    ApartamentoPersona.objects.create(
                        apartamento=apartamento,
                        persona=persona,
                        tipo_residente=tipo_familiar,
                        fecha_ingreso=timezone.localdate(),
                    )
                    messages.success(request, 'Familiar registrado en el apartamento.')
                else:
                    messages.success(request, 'Información del familiar actualizada.')
                return redirect(f"{request.resolver_match.namespace}:module", slug='residentes')

    if modal:
        response = render(request, 'residentes/familiar_form_modal.html', {
            **context(request), 'title': title, 'form': form, 'slug': 'residentes',
            'editing': bool(instance),
        })
        if request.method == 'POST':
            response.status_code = 400
        return response
    return render(request, 'form.html', {
        **context(request), 'title': title, 'form': form, 'slug': 'residentes',
        'editing': bool(instance),
    })


@login_required
def create_view(request, slug):
    _rol, rol_nombre, _role_slug = resolve_schema_role(request.user)
    if slug == 'residentes' and rol_nombre == 'Residente':
        return familiar_form_view(request)
    return save_form(request, slug)


@login_required
def edit_view(request, slug, pk):
    if slug not in MODULES:
        raise Http404
    _rol_obj, rol_nombre, _slug_role = resolve_schema_role(request.user)
    if slug == 'residentes' and rol_nombre == 'Residente':
        obj = get_object_by_key(MODULES[slug][1], pk)
        return familiar_form_view(request, obj)
    if not allowed(request.user, slug, 'editar'):
        return HttpResponseForbidden('Sin permiso')
    obj = get_object_by_key(MODULES[slug][1], pk)
    if slug == 'usuarios' and (
        getattr(getattr(obj, 'estado_usuario', None), 'nombre', '') or ''
    ).strip().casefold() == PENDING_USER_STATUS.casefold():
        return HttpResponseForbidden('Las cuentas pendientes se gestionan desde "Validar usuarios".')
    if rol_nombre == 'Residente':
        apt_id = getattr(obj, 'apartamento_id', None)
        if apt_id and apt_id not in apartamentos_autorizados(request.user):
            return HttpResponseForbidden('Registro de otro apartamento')
    return save_form(request, slug, obj)
