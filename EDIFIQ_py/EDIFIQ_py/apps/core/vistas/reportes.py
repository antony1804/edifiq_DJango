from datetime import date

from apps.core.vistas.comunes import FILTERS, MODULES, SEARCH, STATUS, allowed, object_key, role_required_view, scoped, visita_estado_display
from django.db.models import Exists, OuterRef, Q
from django.http import Http404, HttpResponseForbidden
from apps.core.models import (
    EstadoPaquete,
    EstadoRecibo,
    EstadoReserva,
    TipoDocumento,
    TipoResidente,
    TipoServicio,
    TipoVisita,
)
from apps.core.seguridad.acceso import login_required, resolve_schema_role
from apps.core.consultas.filtros_modulos import (
    apply_recibo_filters,
    apply_reserva_filters,
    apply_visita_filters,
)
from apps.reservas.models import ZonaComun
from apps.residentes.models import ApartamentoPersona, Torre
from apps.core.seguridad.constantes_usuarios import PENDING_USER_STATUS
from apps.core.servicios.reportes_pdf import REPORTE_FIELDS, generar_reporte_pdf


MESES = (
    'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
    'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre',
)


@login_required
def reporte_pdf(request, slug):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if slug not in MODULES:
        raise Http404
    if not allowed(request.user, slug, 'reporte'):
        return HttpResponseForbidden('Sin permiso')
    title, model = MODULES[slug]
    qs = scoped(request.user, slug, model.objects.all())
    _, rol_nombre, _ = resolve_schema_role(request.user)
    q = request.GET.get('q', '').strip()[:100]
    if q:
        cond = Q()
        for field in SEARCH.get(slug, []):
            cond |= Q(**{field + '__icontains': q})
        qs = qs.filter(cond)
    status = request.GET.get('estado', '').strip()[:30]
    if slug == 'visitas':
        qs = apply_visita_filters(request, qs)
    elif slug == 'personas':
        tipo_documento = request.GET.get('tipo_documento', '').strip()
        if tipo_documento.isdecimal():
            qs = qs.filter(tipo_documento_id=int(tipo_documento))
        estado_persona = request.GET.get('estado_persona', '').strip().lower()
        if estado_persona in ('activo', 'activa', '1', 'true', 'si', 'sí'):
            qs = qs.filter(activo=True)
        elif estado_persona in ('inactivo', 'inactiva', '0', 'false', 'no'):
            qs = qs.filter(activo=False)
    elif slug == 'apartamentos':
        torre = request.GET.get('torre', '').strip()
        estado = request.GET.get('estado_apartamento', '').strip().lower()
        vigente = ApartamentoPersona.objects.filter(
            apartamento=OuterRef('pk'),
            fecha_salida__isnull=True,
        )
        qs = qs.annotate(tiene_asignacion=Exists(vigente))
        if torre.isdecimal():
            qs = qs.filter(torre_id=int(torre))
        if estado in ('asignado', 'asignada', '1', 'si', 'sí', 'true'):
            qs = qs.filter(tiene_asignacion=True)
        elif estado in (
            'no_asignado', 'no asignado', 'no_asignada', 'sin_asignar',
            '0', 'no', 'false',
        ):
            qs = qs.filter(tiene_asignacion=False)
    elif slug == 'residentes_apartamentos':
        torre = request.GET.get('asignacion_torre', '').strip()
        tipo = request.GET.get('tipo_residente', '').strip()
        estado = request.GET.get('estado_asignacion_residente', '').strip().lower()
        if torre.isdecimal():
            qs = qs.filter(apartamento__torre_id=int(torre))
        if tipo.isdecimal():
            qs = qs.filter(tipo_residente_id=int(tipo))
        if estado in ('activo', 'activa', 'en_apartamento', 'vigente', '1', 'si', 'sí', 'true'):
            qs = qs.filter(fecha_salida__isnull=True)
        elif estado in ('inactivo', 'inactiva', 'salida', 'retirado', '0', 'no', 'false'):
            qs = qs.filter(fecha_salida__isnull=False)
    elif slug == 'paquetes':
        torre = request.GET.get('paquete_torre', '').strip()
        estado = request.GET.get('paquete_estado', request.GET.get('estado', '')).strip()
        recibido_desde = request.GET.get('recibido_desde', '').strip()
        recibido_hasta = request.GET.get('recibido_hasta', '').strip()
        if torre.isdecimal():
            qs = qs.filter(apartamento__torre_id=int(torre))
        if estado:
            qs = qs.filter(estado_paquete__nombre=estado)
        fecha_desde = _parse_iso_date(recibido_desde)
        fecha_hasta = _parse_iso_date(recibido_hasta)
        if fecha_desde:
            qs = qs.filter(fecha_recepcion__date__gte=fecha_desde)
        if fecha_hasta:
            qs = qs.filter(fecha_recepcion__date__lte=fecha_hasta)
    elif slug == 'recibos':
        qs = apply_recibo_filters(request, qs, rol_nombre)
    elif slug == 'reservas':
        if rol_nombre == 'Vigilante':
            if status:
                qs = qs.filter(estado_reserva__nombre=status)
        else:
            qs = apply_reserva_filters(request, qs)
    elif status and slug in STATUS:
        qs = qs.filter(**{STATUS[slug]: status})
    if slug == 'usuarios':
        usuarios_vista = request.GET.get('vista', 'todos').strip()
        pending = qs.model.objects.filter(
            estado_usuario__nombre__iexact=PENDING_USER_STATUS,
        )
        if rol_nombre == 'Administrador' and usuarios_vista == 'validar':
            qs = qs.filter(pk__in=pending.values('pk'))
        else:
            qs = qs.exclude(pk__in=pending.values('pk'))
    for field in FILTERS.get(slug, ()):
        if slug in (
            'apartamentos',
            'residentes_apartamentos',
            'paquetes',
            'recibos',
            'reservas',
        ):
            continue
        raw = request.GET.get(field, '')
        if raw.isdecimal():
            lookup = field if field.endswith('_id') else f'{field}_id'
            qs = qs.filter(**{lookup: int(raw)})

    if slug == 'usuarios':
        qs = qs.select_related('persona', 'rol', 'estado_usuario')
    filters = _resumen_filtros(request, slug, rol_nombre)
    fields = REPORTE_FIELDS.get(slug, [])
    related_fields = [
        field for field in fields
        if model._meta.get_field(field).is_relation
    ]
    if related_fields:
        qs = qs.select_related(*related_fields)
    total_registros = qs.count()
    objects = list(qs[:2000])
    return generar_reporte_pdf(
        slug,
        title,
        model,
        objects,
        object_key,
        visita_estado_display,
        filtros=filters,
        total_registros=total_registros,
        generated_by=request.user.username,
        generated_by_role=rol_nombre,
    )


def _parse_iso_date(value):
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _resumen_filtros(request, slug, role_name):
    filtros = []
    q = request.GET.get('q', '').strip()[:100]
    if q:
        filtros.append(('Búsqueda', q))

    definiciones = {
        'personas': [
            ('tipo_documento', 'Tipo de documento', TipoDocumento, 'abreviatura'),
            ('estado_persona', 'Estado de persona', None, None),
        ],
        'apartamentos': [
            ('torre', 'Torre', Torre, 'nombre_torre'),
            ('estado_apartamento', 'Ocupación', None, None),
        ],
        'residentes_apartamentos': [
            ('asignacion_torre', 'Torre', Torre, 'nombre_torre'),
            ('tipo_residente', 'Tipo de residente', TipoResidente, 'nombre'),
            ('estado_asignacion_residente', 'Estado de asignación', None, None),
        ],
        'paquetes': [
            ('paquete_torre', 'Torre', Torre, 'nombre_torre'),
            ('paquete_estado', 'Estado del paquete', EstadoPaquete, 'nombre'),
            ('recibido_desde', 'Recibido desde', None, None),
            ('recibido_hasta', 'Recibido hasta', None, None),
        ],
        'recibos': [
            ('recibo_servicio', 'Servicio', TipoServicio, 'nombre'),
            ('recibo_estado', 'Estado del recibo', EstadoRecibo, 'nombre'),
            ('recibo_torre', 'Torre', Torre, 'nombre_torre'),
            ('recibo_mes', 'Mes de emisión', None, None),
            ('recibo_anio', 'Año de emisión', None, None),
        ],
        'visitas': [
            ('visita_tipo', 'Tipo de visita', TipoVisita, 'nombre'),
            ('visita_estado', 'Estado de visita', None, None),
            ('visita_torre', 'Torre', Torre, 'nombre_torre'),
            ('ingreso_desde', 'Ingreso desde', None, None),
            ('salida_desde', 'Salida desde', None, None),
        ],
        'reservas': [
            ('reserva_zona', 'Zona común', ZonaComun, 'nombre'),
            ('reserva_estado', 'Estado de reserva', EstadoReserva, 'nombre'),
            ('reserva_desde', 'Fecha desde', None, None),
            ('reserva_hasta', 'Fecha hasta', None, None),
            ('invitados_minimos', 'Invitados mínimos', None, None),
        ],
    }

    for key, label, model, attribute in definiciones.get(slug, []):
        if slug == 'recibos' and role_name == 'Residente' and key in (
            'recibo_servicio',
            'recibo_torre',
        ):
            continue
        value = request.GET.get(key, '').strip()
        if key == 'paquete_estado' and not value:
            value = request.GET.get('estado', '').strip()
        if not value:
            continue
        if model is not None and value.isdecimal():
            obj = model.objects.filter(pk=int(value)).first()
            if obj is None:
                continue
            value = str(getattr(obj, attribute))
        elif key == 'recibo_mes':
            if not value.isdecimal() or not 1 <= int(value) <= 12:
                continue
            value = MESES[int(value) - 1]
        elif key == 'recibo_anio':
            if not value.isdecimal() or not 1 <= int(value) <= 9999:
                continue
        elif key == 'visita_estado':
            value = {
                'pendiente': 'Pendiente por autorizar',
                'autorizada': 'Autorizada',
                'finalizada': 'Finalizada',
                'cancelada': 'Cancelada',
            }.get(value)
            if value is None:
                continue
        elif key == 'estado_persona':
            value = {
                'activo': 'Activo',
                'activa': 'Activo',
                '1': 'Activo',
                'true': 'Activo',
                'si': 'Activo',
                'sí': 'Activo',
                'inactivo': 'Inactivo',
                'inactiva': 'Inactivo',
                '0': 'Inactivo',
                'false': 'Inactivo',
                'no': 'Inactivo',
            }.get(value.lower())
            if value is None:
                continue
        elif key == 'estado_apartamento':
            value = {
                'asignado': 'Asignado',
                'asignada': 'Asignado',
                '1': 'Asignado',
                'si': 'Asignado',
                'sí': 'Asignado',
                'true': 'Asignado',
                'no_asignado': 'No asignado',
                'no asignado': 'No asignado',
                'no_asignada': 'No asignado',
                'sin_asignar': 'No asignado',
                '0': 'No asignado',
                'no': 'No asignado',
                'false': 'No asignado',
            }.get(value.lower())
            if value is None:
                continue
        elif key == 'estado_asignacion_residente':
            value = {
                'activo': 'Activo (en apartamento)',
                'activa': 'Activo (en apartamento)',
                'en_apartamento': 'Activo (en apartamento)',
                'vigente': 'Activo (en apartamento)',
                '1': 'Activo (en apartamento)',
                'si': 'Activo (en apartamento)',
                'sí': 'Activo (en apartamento)',
                'true': 'Activo (en apartamento)',
                'inactivo': 'Con salida / inactivo',
                'inactiva': 'Con salida / inactivo',
                'salida': 'Con salida / inactivo',
                'retirado': 'Con salida / inactivo',
                '0': 'Con salida / inactivo',
                'no': 'Con salida / inactivo',
                'false': 'Con salida / inactivo',
            }.get(value.lower())
            if value is None:
                continue
        elif key == 'reserva_estado' and value not in (
            'Pendiente',
            'Aprobada',
            'Cancelada',
        ):
            continue
        elif key in (
            'recibido_desde',
            'recibido_hasta',
            'ingreso_desde',
            'salida_desde',
            'reserva_desde',
            'reserva_hasta',
        ):
            parsed_date = _parse_iso_date(value)
            if parsed_date is None:
                continue
            value = parsed_date.strftime('%d/%m/%Y')
        elif key == 'invitados_minimos' and not value.isdecimal():
            continue
        filtros.append((label, value))

    generic_status = request.GET.get('estado', '').strip()
    custom_status_key = {
        'personas': 'estado_persona',
        'apartamentos': 'estado_apartamento',
        'residentes_apartamentos': 'estado_asignacion_residente',
        'paquetes': 'paquete_estado',
        'recibos': 'recibo_estado',
        'visitas': 'visita_estado',
        'reservas': 'reserva_estado',
    }.get(slug)
    if generic_status and (
        not custom_status_key
        or (slug == 'reservas' and role_name == 'Vigilante')
    ):
        filtros.append(('Estado', generic_status))

    for field in FILTERS.get(slug, ()):
        if slug in ('apartamentos', 'residentes_apartamentos', 'paquetes', 'recibos'):
            continue
        value = request.GET.get(field, '').strip()
        if value.isdecimal():
            filtros.append((field.replace('_', ' ').title(), value))

    if slug == 'usuarios':
        vista = request.GET.get('vista', '').strip()
        if role_name == 'Administrador' and vista == 'validar':
            filtros.append(('Vista', 'Usuarios pendientes de validar'))

    return filtros
