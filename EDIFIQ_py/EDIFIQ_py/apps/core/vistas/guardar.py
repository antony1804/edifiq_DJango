from apps.core.vistas.comunes import FILTERS, MODULES, allowed, context, role_required_view, visita_estado_display
from django.contrib import messages
from django.db import transaction
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from apps.core.models import EstadoRecibo, EstadoReserva, EstadoVisita
from apps.residentes.models import Apartamento
from apps.core.seguridad.acceso import apartamentos_autorizados, resolve_schema_role
from apps.core.forms import AsignacionResidenteForm, UsuarioForm, form_for
from apps.core.servicios.notificaciones.correo import schedule_receipt_created_email, schedule_visit_arrived_email
from apps.core.servicios.notificaciones.paquetes import schedule_package_received_email


@transaction.atomic
def save_form(request, slug, instance=None):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug == 'perfiles':
        return redirect(f"{request.resolver_match.namespace}:module", slug='usuarios')
    if slug not in MODULES:
        raise Http404
    action = 'editar' if instance else 'crear'
    if not allowed(request.user, slug, action):
        return HttpResponseForbidden('Sin permiso para modificar este módulo')
    title, model = MODULES[slug]
    _rol_obj, rol_nombre, _slug_role = resolve_schema_role(request.user)
    if slug == 'recibos' and rol_nombre not in ('Administrador', 'Vigilante'):
        return HttpResponseForbidden('Solo el administrador y el vigilante pueden registrar o editar recibos')

    if slug == 'usuarios':
        Form = UsuarioForm
    elif slug == 'residentes_apartamentos':
        Form = AsignacionResidenteForm
    else:
        Form = form_for(model)

    initial = {}
    if instance is None and request.method != 'POST':
        for field in FILTERS.get(slug, ()):
            raw = request.GET.get(field, '')
            if raw.isdecimal():
                initial[field] = int(raw)
    if slug == 'residentes' and rol_nombre == 'Residente':
        ids = apartamentos_autorizados(request.user)
        if not ids:
            return HttpResponseForbidden('No tienes un vínculo activo como propietario o arrendatario')
        if instance and instance.apartamento_id not in ids:
            return HttpResponseForbidden('No puedes modificar vínculos de otro apartamento')
        if len(ids) == 1:
            initial['apartamento'] = ids[0]

    form_kwargs = {'instance': instance, 'initial': initial}
    if slug in ('residentes', 'paquetes', 'reservas'):
        form_kwargs['usuario'] = request.user
    if slug in ('visitas', 'reservas'):
        form_kwargs['rol_actual'] = rol_nombre
    if slug == 'usuarios':
        form_kwargs['rol_actual'] = rol_nombre
    if slug == 'paquetes' and rol_nombre == 'Residente':
        return HttpResponseForbidden('No puedes registrar ni modificar paquetes')
    form = Form(request.POST or None, **form_kwargs)
    if slug == 'visitas':
        form.fields['estado_display'].initial = (
            visita_estado_display(instance)
            if instance
            else ('Autorizada' if rol_nombre == 'Residente' else 'Pendiente por autorizar')
        )

    if slug == 'residentes' and rol_nombre == 'Residente':
        ids = apartamentos_autorizados(request.user)
        if len(ids) == 1 and 'apartamento' in form.fields:
            form.fields['apartamento'].disabled = True
            form.fields['apartamento'].initial = ids[0]
    if slug == 'visitas' and rol_nombre == 'Residente':
        ids = apartamentos_autorizados(request.user)
        if not ids:
            return HttpResponseForbidden('No tienes un vínculo activo como propietario o arrendatario')
        if 'apartamento' in form.fields:
            form.fields['apartamento'].queryset = Apartamento.objects.filter(pk__in=ids)
            if len(ids) == 1:
                form.fields['apartamento'].disabled = True
                form.fields['apartamento'].initial = ids[0]
    if slug == 'visitas' and rol_nombre == 'Vigilante':
        if instance and 'apartamento' in form.fields:
            form.fields['apartamento'].disabled = True
    if rol_nombre == 'Residente' and slug == 'reservas':
        if not apartamentos_autorizados(request.user):
            return HttpResponseForbidden('No tienes un apartamento autorizado')

    modal_persona = slug == 'personas' and (request.GET.get('modal') == '1' or request.POST.get('modal') == '1')
    modal_torre = slug == 'torres' and bool(instance) and (request.GET.get('modal') == '1' or request.POST.get('modal') == '1')
    modal_apartamento = slug == 'apartamentos' and (request.GET.get('modal') == '1' or request.POST.get('modal') == '1')
    modal_asignacion = slug == 'residentes_apartamentos' and (request.GET.get('modal') == '1' or request.POST.get('modal') == '1')
    modal_paquete = slug == 'paquetes' and (request.GET.get('modal') == '1' or request.POST.get('modal') == '1')
    modal_usuario = slug == 'usuarios' and (
        request.GET.get('modal') == '1' or request.POST.get('modal') == '1'
    )
    modal_reserva = slug == 'reservas' and (
        request.GET.get('modal') == '1' or request.POST.get('modal') == '1'
    )
    modal_zona = slug == 'zonas' and (request.GET.get('modal') == '1' or request.POST.get('modal') == '1')
    modal_visita = slug == 'visitas' and (
        request.GET.get('modal') == '1' or request.POST.get('modal') == '1'
    )
    modal_recibo = slug == 'recibos' and (
        request.GET.get('modal') == '1' or request.POST.get('modal') == '1'
    )

    if request.method == 'POST' and form.is_valid():
        if slug == 'usuarios':
            with transaction.atomic():
                obj = form.save()
            messages.success(request, 'Usuario guardado correctamente')
            return redirect(f"{request.resolver_match.namespace}:module", slug='usuarios')

        previous_paquete_status = (
            getattr(getattr(instance, 'estado_paquete', None), 'nombre', '')
            if slug == 'paquetes' and instance
            else ''
        )
        obj = form.save(commit=False)
        if slug == 'recibos' and instance is None:
            estado_pendiente = EstadoRecibo.objects.filter(nombre__iexact='Pendiente').first()
            if estado_pendiente is None:
                form.add_error(None, 'Falta el estado de recibo "Pendiente" en la base de datos.')
                template = 'recibos/form_modal.html' if modal_recibo else 'form.html'
                response = render(request, template, {
                    **context(request), 'title': title, 'form': form, 'slug': slug,
                    'editing': False,
                })
                response.status_code = 400
                return response
            obj.estado_recibo = estado_pendiente
        if rol_nombre == 'Residente' and slug == 'reservas':
            apartment_ids = apartamentos_autorizados(request.user)
            if 'apartamento' in form.cleaned_data:
                obj.apartamento = form.cleaned_data['apartamento']
            elif instance is None and apartment_ids:
                obj.apartamento = get_object_or_404(Apartamento, pk=apartment_ids[0])
        if rol_nombre == 'Residente' and slug in ('residentes', 'residentes_apartamentos', 'visitas', 'reservas'):
            ids = apartamentos_autorizados(request.user)
            if getattr(obj, 'apartamento_id', None) not in ids:
                return HttpResponseForbidden('Apartamento no autorizado')

        if rol_nombre == 'Residente' and slug == 'reservas':
            if instance is None:
                pendiente = EstadoReserva.objects.filter(nombre__iexact='Pendiente').first()
                if pendiente is None:
                    form.add_error(None, 'Falta el estado de reserva "Pendiente" en la base de datos.')
                    if modal_reserva:
                        response = render(request, 'reservas/form_modal.html', {
                            **context(request), 'title': title, 'form': form, 'slug': slug,
                            'editing': False,
                        })
                        response.status_code = 400
                        return response
                    return render(request, 'form.html', {
                        **context(request), 'title': title, 'form': form, 'slug': slug,
                        'editing': False,
                    })
                obj.estado_reserva = pendiente

        if slug == 'visitas':
            if instance is None:
                estado_pendiente = EstadoVisita.objects.filter(nombre__iexact='Pendiente').first()
                if estado_pendiente is None:
                    form.add_error(None, 'Falta el estado de visita "Pendiente" en la base de datos.')
                    if modal_visita:
                        resp = render(request, 'visitas/form_modal.html', {
                            **context(request), 'title': title, 'form': form, 'slug': slug,
                            'editing': False, 'modal_visita': True,
                        })
                        resp.status_code = 400
                        return resp
                    return render(request, 'form.html', {
                        **context(request), 'title': title, 'form': form, 'slug': slug, 'editing': False,
                    })
                obj.estado_visita = estado_pendiente
                obj.autorizada = rol_nombre == 'Residente'
            if obj.fecha_salida and rol_nombre in ('Administrador', 'Vigilante'):
                estado_finalizada = EstadoVisita.objects.filter(nombre__iexact='Finalizada').first()
                if estado_finalizada is None:
                    form.add_error(None, 'Falta el estado de visita "Finalizada" en la base de datos.')
                    if modal_visita:
                        resp = render(request, 'visitas/form_modal.html', {
                            **context(request), 'title': title, 'form': form, 'slug': slug,
                            'editing': bool(instance), 'modal_visita': True,
                        })
                        resp.status_code = 400
                        return resp
                    return render(request, 'form.html', {
                        **context(request), 'title': title, 'form': form, 'slug': slug,
                        'editing': bool(instance),
                    })
                obj.estado_visita = estado_finalizada
                obj.autorizada = True

        if slug == 'paquetes':
            estado_nombre = getattr(getattr(obj, 'estado_paquete', None), 'nombre', '')
            # Recepción: al registrar debe quedar con hora real si no viene informada.
            if not instance and not getattr(obj, 'fecha_recepcion', None):
                obj.fecha_recepcion = timezone.now()
            if estado_nombre == 'Entregado' and not obj.fecha_entrega:
                obj.fecha_entrega = timezone.now()
            # Si sigue recibido/pendiente, no debe tener fecha de entrega.
            if estado_nombre == 'Recibido':
                obj.fecha_entrega = None
                obj.persona = None

        obj.save()
        if slug == 'paquetes':
            schedule_package_received_email(
                obj.pk,
                created=instance is None,
                previous_status=previous_paquete_status,
                current_status=getattr(getattr(obj, 'estado_paquete', None), 'nombre', ''),
            )
        if slug == 'recibos' and instance is None:
            schedule_receipt_created_email(obj.pk)
        if (
            slug == 'visitas'
            and instance is None
            and rol_nombre in ('Administrador', 'Vigilante')
        ):
            schedule_visit_arrived_email(obj.pk)
        if hasattr(form, 'save_m2m'):
            try:
                form.save_m2m()
            except Exception:
                pass
        messages.success(request, 'Registro guardado correctamente')
        return redirect(f"{request.resolver_match.namespace}:module", slug=slug)

    if modal_usuario:
        status_code = 400 if request.method == 'POST' else 200
        response = render(request, 'usuarios/form_modal.html', {
            **context(request), 'title': title, 'form': form, 'slug': slug,
            'editing': bool(instance),
        })
        response.status_code = status_code
        return response

    if modal_persona:
        status_code = 400 if request.method == 'POST' else 200
        resp = render(request, 'personas/edit_modal_form.html', {
            **context(request), 'title': title, 'form': form, 'slug': slug, 'editing': bool(instance), 'modal_persona': True,
        })
        resp.status_code = status_code
        return resp

    if modal_torre:
        status_code = 400 if request.method == 'POST' else 200
        resp = render(request, 'torres/edit_modal_form.html', {
            **context(request), 'title': title, 'form': form, 'slug': slug, 'editing': bool(instance), 'modal_torre': True,
        })
        resp.status_code = status_code
        return resp

    if modal_apartamento:
        status_code = 400 if request.method == 'POST' else 200
        resp = render(request, 'apartamentos/form_modal.html', {
            **context(request), 'title': title, 'form': form, 'slug': slug, 'editing': bool(instance), 'modal_apartamento': True,
        })
        resp.status_code = status_code
        return resp

    if modal_asignacion:
        status_code = 400 if request.method == 'POST' else 200
        resp = render(request, 'residentes_asignaciones/form_modal.html', {
            **context(request), 'title': title, 'form': form, 'slug': slug, 'editing': bool(instance), 'modal_asignacion': True,
        })
        resp.status_code = status_code
        return resp

    if modal_paquete:
        status_code = 400 if request.method == 'POST' else 200
        resp = render(request, 'paquetes/form_modal.html', {
            **context(request), 'title': title, 'form': form, 'slug': slug, 'editing': bool(instance), 'modal_paquete': True,
        })
        resp.status_code = status_code
        return resp

    if modal_reserva:
        status_code = 400 if request.method == 'POST' else 200
        response = render(request, 'reservas/form_modal.html', {
            **context(request), 'title': title, 'form': form, 'slug': slug,
            'editing': bool(instance),
        })
        response.status_code = status_code
        return response

    if modal_recibo:
        status_code = 400 if request.method == 'POST' else 200
        response = render(request, 'recibos/form_modal.html', {
            **context(request), 'title': title, 'form': form, 'slug': slug,
            'editing': bool(instance),
        })
        response.status_code = status_code
        return response

    if modal_zona:
        status_code = 400 if request.method == 'POST' else 200
        resp = render(request, 'zonas/form_modal.html', {
            **context(request), 'title': title, 'form': form, 'slug': slug, 'editing': bool(instance),
        })
        resp.status_code = status_code
        return resp

    if modal_visita:
        status_code = 400 if request.method == 'POST' else 200
        resp = render(request, 'visitas/form_modal.html', {
            **context(request), 'title': title, 'form': form, 'slug': slug,
            'editing': bool(instance), 'modal_visita': True,
        })
        resp.status_code = status_code
        return resp

    return render(request, 'form.html', {**context(request), 'title': title, 'form': form, 'slug': slug, 'editing': bool(instance)})
