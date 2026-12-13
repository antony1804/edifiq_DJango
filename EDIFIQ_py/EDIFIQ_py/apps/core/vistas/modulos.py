from apps.core.vistas.comunes import FILTERS, MODULES, SEARCH, STATUS, VISIT_STATUS_FILTERS, allowed, context, is_composite_model, object_key, related_links, role_required_view, scoped, visita_estado_display
from django.db.models import Exists, OuterRef, Q
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import redirect, render
from apps.core.models import EstadoPaquete, TipoDocumento, TipoResidente, TipoServicio, TipoVisita, Usuario as UsuarioEsquema
from apps.reservas.models import ZonaComun
from apps.residentes.models import ApartamentoPersona, Torre
from apps.core.seguridad.acceso import has_action, login_required, resolve_schema_role
from apps.core.consultas.filtros_modulos import apply_recibo_filters, apply_reserva_filters, apply_visita_filters
from apps.core.consultas.filas_modulos import build_module_rows
from apps.core.vistas.residentes import render_mi_apartamento
from apps.core.seguridad.constantes_usuarios import PENDING_USER_STATUS


@login_required
def module_view(request, slug):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug == 'perfiles':
        return redirect(f"{request.resolver_match.namespace}:module", slug='usuarios')
    if slug not in MODULES:
        raise Http404
    if not allowed(request.user, slug, 'ver'):
        return HttpResponseForbidden('Sin permiso para este módulo')

    _rol_obj, rol_nombre, _slug_role = resolve_schema_role(request.user)
    if slug == 'apartamentos' and rol_nombre == 'Residente':
        return render_mi_apartamento(
            request,
            page_context=context(request),
            object_key=object_key,
            can_edit_familiares=allowed(request.user, 'residentes', 'editar'),
            can_delete_familiares=allowed(
                request.user,
                'residentes',
                'eliminar',
            ),
        )

    title, model = MODULES[slug]
    if slug == 'residentes' and rol_nombre == 'Residente':
        title = 'Familiares'
    qs = scoped(request.user, slug, model.objects.all())
    recibo_anios = (
        sorted(
            {year.year for year in qs.dates('fecha_emision', 'year', order='DESC')},
            reverse=True,
        )
        if slug == 'recibos'
        else []
    )
    usuarios_vista = request.GET.get('vista', 'todos').strip()
    if usuarios_vista not in ('todos', 'validar'):
        usuarios_vista = 'todos'
    if slug == 'usuarios':
        pending_users = UsuarioEsquema.objects.filter(
            estado_usuario__nombre__iexact=PENDING_USER_STATUS
        )
        if rol_nombre == 'Administrador' and usuarios_vista == 'validar':
            qs = qs.filter(pk__in=pending_users.values('pk'))
        else:
            usuarios_vista = 'todos'
            qs = qs.exclude(pk__in=pending_users.values('pk'))
    if slug == 'residentes' and rol_nombre == 'Residente':
        qs = qs.filter(tipo_residente__nombre__iexact='Familiar', fecha_salida__isnull=True)
    q = request.GET.get('q', '').strip()[:100]
    status = request.GET.get('estado', '').strip()[:30]
    persona_tipo_documento = request.GET.get('tipo_documento', '').strip()
    persona_estado = request.GET.get('estado_persona', '').strip().lower()
    apartamento_torre = request.GET.get('torre', '').strip()
    apartamento_estado = request.GET.get('estado_apartamento', '').strip().lower()
    asignacion_torre = request.GET.get('asignacion_torre', '').strip()
    asignacion_tipo = request.GET.get('tipo_residente', '').strip()
    asignacion_estado = request.GET.get('estado_asignacion_residente', '').strip().lower()
    paquete_torre = request.GET.get('paquete_torre', '').strip()
    paquete_estado = request.GET.get('paquete_estado', request.GET.get('estado', '')).strip()
    recibido_desde = request.GET.get('recibido_desde', '').strip()
    recibido_hasta = request.GET.get('recibido_hasta', '').strip()
    if q:
        condition = Q()
        for field in SEARCH.get(slug, []):
            condition |= Q(**{field + '__icontains': q})
        qs = qs.filter(condition)

    if slug == 'personas':
        if persona_tipo_documento.isdecimal():
            qs = qs.filter(tipo_documento_id=int(persona_tipo_documento))
        if persona_estado in ('activo', 'activa', '1', 'true', 'si', 'sí'):
            qs = qs.filter(activo=True)
        elif persona_estado in ('inactivo', 'inactiva', '0', 'false', 'no'):
            qs = qs.filter(activo=False)
    elif slug == 'apartamentos':
        # Estado de ocupación (asignado/no asignado) calculado por vínculos vigentes.
        vigente_qs = ApartamentoPersona.objects.filter(apartamento=OuterRef('pk'), fecha_salida__isnull=True)
        qs = qs.annotate(tiene_asignacion=Exists(vigente_qs))
        if apartamento_torre.isdecimal():
            qs = qs.filter(torre_id=int(apartamento_torre))
        if apartamento_estado in ('asignado', 'asignada', '1', 'si', 'sí', 'true'):
            qs = qs.filter(tiene_asignacion=True)
        elif apartamento_estado in ('no_asignado', 'no asignado', 'no_asignada', 'sin_asignar', '0', 'no', 'false'):
            qs = qs.filter(tiene_asignacion=False)
    elif slug == 'residentes_apartamentos':
        if asignacion_torre.isdecimal():
            qs = qs.filter(apartamento__torre_id=int(asignacion_torre))
        if asignacion_tipo.isdecimal():
            qs = qs.filter(tipo_residente_id=int(asignacion_tipo))
        if asignacion_estado in ('activo', 'activa', 'en_apartamento', 'vigente', '1', 'si', 'sí', 'true'):
            qs = qs.filter(fecha_salida__isnull=True)
        elif asignacion_estado in ('inactivo', 'inactiva', 'salida', 'retirado', '0', 'no', 'false'):
            qs = qs.filter(fecha_salida__isnull=False)
    elif slug == 'visitas':
        qs = apply_visita_filters(request, qs)
    elif slug == 'reservas':
        if rol_nombre == 'Vigilante':
            if status:
                qs = qs.filter(estado_reserva__nombre=status)
        else:
            qs = apply_reserva_filters(request, qs)
    elif slug == 'paquetes':
        if paquete_torre.isdecimal():
            qs = qs.filter(apartamento__torre_id=int(paquete_torre))
        if paquete_estado:
            qs = qs.filter(estado_paquete__nombre=paquete_estado)
        import datetime
        def _parse_date(s):
            try:
                return datetime.date.fromisoformat(s)
            except Exception:
                return None
        d1 = _parse_date(recibido_desde)
        d2 = _parse_date(recibido_hasta)
        if d1:
            qs = qs.filter(fecha_recepcion__date__gte=d1)
        if d2:
            qs = qs.filter(fecha_recepcion__date__lte=d2)
    elif slug == 'recibos':
        qs = apply_recibo_filters(request, qs, rol_nombre)
    elif status and slug in STATUS and slug != 'visitas':
        qs = qs.filter(**{STATUS[slug]: status})

    active_relations = {}
    for field in FILTERS.get(slug, ()):
        if slug == 'personas' and field == 'pk':
            # Personas se filtra por id explícitamente en la barra/listado solo cuando aplica; evitamos UI de relación oculta aquí.
            pass
        if slug == 'apartamentos' and field == 'torre':
            # Se maneja con filtro dedicado de UI.
            continue
        if slug == 'residentes_apartamentos':
            # Filtros dedicados en UI (torre, tipo, estado).
            continue
        if slug == 'paquetes':
            # Filtros dedicados en UI (estado, torre, recibido desde/hasta).
            continue
        if slug == 'recibos':
            # Filtros dedicados en UI (servicio, estado y torre).
            continue
        if slug == 'reservas':
            # Filtros dedicados en UI para zona, estado, fechas y número de invitados.
            continue
        raw = request.GET.get(field, '')
        if raw.isdecimal():
            lookup = field if field.endswith('_id') else f'{field}_id'
            qs = qs.filter(**{lookup: int(raw)})
            active_relations[field] = raw

    rows, resident_groups, states = build_module_rows(
        request,
        slug,
        rol_nombre,
        qs,
        model,
        make_object_key=object_key,
        get_related_links=related_links,
        display_visit_status=visita_estado_display,
        is_composite_model=is_composite_model,
    )

    persona_tipo_documentos = list(TipoDocumento.objects.all().order_by('id_tipo_documento')) if slug == 'personas' else []
    persona_estado_choices = [('activo', 'Activo'), ('inactivo', 'Inactivo')] if slug == 'personas' else []
    apartamento_torres = list(Torre.objects.all().order_by('nombre_torre')) if slug == 'apartamentos' else []
    apartamento_estado_choices = [('asignado', 'Asignado'), ('no_asignado', 'No asignado')] if slug == 'apartamentos' else []
    asignacion_torres = list(Torre.objects.all().order_by('nombre_torre')) if slug == 'residentes_apartamentos' else []
    asignacion_tipos = list(TipoResidente.objects.filter(nombre__in=['Propietario', 'Arrendatario', 'Familiar']).order_by('id_tipo_residente')) if slug == 'residentes_apartamentos' else []
    asignacion_estado_choices = [('activo', 'Activo (en apartamento)'), ('salida', 'Con salida / inactivo')] if slug == 'residentes_apartamentos' else []
    paquete_torres = list(Torre.objects.all().order_by('nombre_torre')) if slug == 'paquetes' else []
    paquete_estado_choices = [(e.nombre, e.nombre) for e in EstadoPaquete.objects.all().order_by('id_estado_paquete')] if slug == 'paquetes' else []
    recibo_servicios = list(
        TipoServicio.objects.filter(
            nombre__in=('Administración', 'Agua', 'Luz', 'Gas', 'Internet')
        ).order_by('nombre')
    ) if slug == 'recibos' else []
    recibo_torres = list(Torre.objects.all().order_by('nombre_torre')) if slug == 'recibos' and rol_nombre != 'Residente' else []
    visita_tipos = list(TipoVisita.objects.all().order_by('nombre')) if slug == 'visitas' else []
    visita_torres = list(Torre.objects.all().order_by('nombre_torre')) if slug == 'visitas' else []
    reserva_zonas = list(ZonaComun.objects.all().order_by('nombre')) if slug == 'reservas' else []

    can_create = allowed(request.user, slug, 'crear')
    can_edit = allowed(request.user, slug, 'editar')
    can_delete = allowed(request.user, slug, 'eliminar')
    if slug == 'personas':
        can_delete = False  # Historial: no se eliminan personas, se inactivan.
    _rol_obj, _rol_nombre, _slug_role = resolve_schema_role(request.user)
    if slug == 'paquetes' and _rol_nombre == 'Residente':
        # El residente solo consulta sus paquetes (no registra, edita ni elimina).
        can_create = False
        can_edit = False
        can_delete = False
    if slug == 'recibos' and _rol_nombre == 'Residente':
        can_create = False
        can_edit = False
        can_delete = False
    visita_tipo = request.GET.get('visita_tipo', '').strip()
    visita_estado = request.GET.get('visita_estado', '').strip()
    visita_torre = request.GET.get('visita_torre', '').strip()
    ingreso_desde = request.GET.get('ingreso_desde', '').strip()
    salida_desde = request.GET.get('salida_desde', '').strip()
    reserva_zona = request.GET.get('reserva_zona', '').strip()
    reserva_estado = request.GET.get('reserva_estado', '').strip()
    reserva_desde = request.GET.get('reserva_desde', '').strip()
    reserva_hasta = request.GET.get('reserva_hasta', '').strip()
    invitados_minimos = request.GET.get('invitados_minimos', '').strip()
    recibo_servicio = request.GET.get('recibo_servicio', '').strip()
    recibo_estado = request.GET.get('recibo_estado', '').strip()
    recibo_torre = request.GET.get('recibo_torre', '').strip()
    recibo_mes = request.GET.get('recibo_mes', '').strip()
    recibo_anio = request.GET.get('recibo_anio', '').strip()
    if recibo_anio.isdecimal() and int(recibo_anio) not in recibo_anios:
        recibo_anios.append(int(recibo_anio))
        recibo_anios.sort(reverse=True)
    return render(request, 'module.html', {
        **context(request), 'title': title, 'slug': slug, 'rows': rows,
        'resident_groups': resident_groups, 'active_relations': active_relations,
        'q': q, 'estado': status, 'states': states,
        'usuarios_vista': usuarios_vista,
        'can_create': can_create,
        'can_edit': can_edit,
        'can_delete': can_delete,
        'can_report': allowed(request.user, slug, 'reporte'),
        'can_bulk': slug == 'torres' and has_action(request.user, 'torre_masiva'),
        'composite': is_composite_model(model),
        'persona_tipo_documentos': persona_tipo_documentos,
        'persona_tipo_documento': persona_tipo_documento,
        'persona_estado': persona_estado,
        'persona_estado_choices': persona_estado_choices,
        'apartamento_torres': apartamento_torres,
        'apartamento_torre': apartamento_torre,
        'apartamento_estado': apartamento_estado,
        'apartamento_estado_choices': apartamento_estado_choices,
        'asignacion_torres': asignacion_torres,
        'asignacion_tipos': asignacion_tipos,
        'asignacion_torre': asignacion_torre,
        'asignacion_tipo': asignacion_tipo,
        'asignacion_estado': asignacion_estado,
        'asignacion_estado_choices': asignacion_estado_choices,
        'paquete_torres': paquete_torres,
        'paquete_estado_choices': paquete_estado_choices,
        'paquete_torre': paquete_torre,
        'paquete_estado': paquete_estado,
        'recibido_desde': recibido_desde,
        'recibido_hasta': recibido_hasta,
        'recibo_servicios': recibo_servicios,
        'recibo_torres': recibo_torres,
        'recibo_servicio': recibo_servicio,
        'recibo_estado': recibo_estado,
        'recibo_torre': recibo_torre,
        'recibo_mes': recibo_mes,
        'recibo_anio': recibo_anio,
        'recibo_anios': recibo_anios,
        'visita_tipos': visita_tipos,
        'visita_torres': visita_torres,
        'visita_estado_choices': VISIT_STATUS_FILTERS,
        'visita_tipo': visita_tipo,
        'visita_estado': visita_estado,
        'visita_torre': visita_torre,
        'ingreso_desde': ingreso_desde,
        'salida_desde': salida_desde,
        'reserva_zonas': reserva_zonas,
        'reserva_zona': reserva_zona,
        'reserva_estado': reserva_estado,
        'reserva_desde': reserva_desde,
        'reserva_hasta': reserva_hasta,
        'invitados_minimos': invitados_minimos,
    })
