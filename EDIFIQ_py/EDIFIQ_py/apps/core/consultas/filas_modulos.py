from apps.core.models import (
    EstadoPaquete,
    EstadoRecibo,
    EstadoReserva,
    EstadoVisita,
)
from apps.residentes.models import ApartamentoPersona


def build_module_rows(
    request,
    slug,
    role_name,
    queryset,
    model,
    *,
    make_object_key,
    get_related_links,
    display_visit_status,
    is_composite_model,
):
    resident_groups = None
    if slug == 'residentes' and role_name == 'Residente':
        items = list(
            queryset.select_related(
                'persona',
                'persona__tipo_documento',
                'apartamento__torre',
                'tipo_residente',
            )
            .order_by('persona__apellidos', 'persona__nombres')[:100]
        )
    elif slug == 'residentes':
        person_ids = list(
            queryset.order_by('persona_id')
            .values_list('persona_id', flat=True)
            .distinct()[:100]
        )
        relations = list(
            queryset.filter(persona_id__in=person_ids)
            .select_related('persona', 'apartamento__torre', 'tipo_residente')
            .order_by(
                'persona__nombres',
                'persona__apellidos',
                'apartamento__torre__nombre_torre',
                'apartamento__numero_apartamento',
            )
        )
        groups_by_person = {}
        for relation in relations:
            group = groups_by_person.setdefault(
                relation.persona_id,
                {'persona': relation.persona, 'relations': [], 'types': set()},
            )
            relation.display_tipo = getattr(relation.tipo_residente, 'nombre', '')
            relation.display_activo = relation.fecha_salida is None
            relation.row_key = make_object_key(model, relation)
            group['relations'].append(relation)
            group['types'].add(relation.display_tipo)
        resident_groups = list(groups_by_person.values())
        for group in resident_groups:
            group['types_label'] = ', '.join(
                sorted(value for value in group['types'] if value)
            )
        items = []
    elif slug == 'personas':
        items = list(
            queryset.select_related('tipo_documento').order_by('id_persona')[:100]
        )
    elif slug == 'apartamentos':
        items = list(
            queryset.select_related('torre')
            .order_by('torre__nombre_torre', 'numero_apartamento')[:100]
        )
        apartment_ids = [apartment.pk for apartment in items]
        assigned_apartments = set(
            ApartamentoPersona.objects.filter(
                apartamento_id__in=apartment_ids,
                fecha_salida__isnull=True,
            )
            .values_list('apartamento_id', flat=True)
            .distinct()
        ) if apartment_ids else set()
        for apartment in items:
            is_assigned = getattr(
                apartment,
                'tiene_asignacion',
                apartment.pk in assigned_apartments,
            )
            apartment.estado_asignacion = (
                'Asignado' if is_assigned else 'No asignado'
            )
    elif slug == 'residentes_apartamentos':
        items = list(
            queryset.select_related(
                'apartamento',
                'apartamento__torre',
                'persona',
                'tipo_residente',
            )
            .order_by(
                'apartamento__torre__nombre_torre',
                'apartamento__numero_apartamento',
                '-fecha_ingreso',
                'persona__apellidos',
                'persona__nombres',
            )[:100]
        )
    elif slug == 'visitas':
        items = list(
            queryset.select_related(
                'tipo_visita',
                'tipo_documento',
                'apartamento__torre',
                'estado_visita',
            )
            .order_by('-fecha_ingreso', '-pk')[:100]
        )
    elif slug == 'reservas':
        items = list(
            queryset.select_related('zona', 'apartamento__torre', 'estado_reserva')
            .order_by('-fecha_reserva', 'hora_inicio', '-pk')[:100]
        )
    elif slug == 'paquetes':
        items = list(
            queryset.select_related(
                'apartamento',
                'apartamento__torre',
                'estado_paquete',
                'persona',
                'persona__tipo_documento',
            )
            .order_by('-fecha_recepcion', '-pk')[:100]
        )
    elif slug == 'recibos':
        items = list(
            queryset.select_related(
                'tipo_servicio',
                'apartamento',
                'apartamento__torre',
                'estado_recibo',
            )
            .order_by('-fecha_emision', '-pk')[:100]
        )
    elif slug == 'usuarios':
        items = list(
            queryset.select_related(
                'persona',
                'persona__tipo_documento',
                'rol',
                'estado_usuario',
            )
            .order_by('-pk')[:100]
        )
    elif is_composite_model(model):
        items = list(queryset[:100])
    else:
        items = list(queryset.order_by('-pk')[:100])

    states = []
    if slug == 'visitas':
        states = [
            (state.nombre, state.nombre)
            for state in EstadoVisita.objects.all().order_by('id_estado_visita')
        ]
    elif slug == 'paquetes':
        states = [
            (state.nombre, state.nombre)
            for state in EstadoPaquete.objects.all().order_by('id_estado_paquete')
        ]
    elif slug == 'recibos':
        states = [
            (state.nombre, state.nombre)
            for state in EstadoRecibo.objects.filter(
                nombre__in=('Pendiente', 'Pagado')
            ).order_by('id_estado_recibo')
        ]
    elif slug == 'reservas':
        states = [
            (state.nombre, state.nombre)
            for state in EstadoReserva.objects.filter(
                nombre__in=('Pendiente', 'Aprobada', 'Cancelada')
            ).order_by('id_estado_reserva')
        ]

    apartment_links_by_person = {}
    if slug == 'personas' and role_name == 'Vigilante' and items:
        person_ids = [item.pk for item in items]
        apartment_links = (
            ApartamentoPersona.objects.filter(
                persona_id__in=person_ids,
                fecha_salida__isnull=True,
            )
            .select_related('apartamento__torre')
            .order_by(
                'persona_id',
                'apartamento__torre__nombre_torre',
                'apartamento__numero_apartamento',
            )
        )
        for link in apartment_links:
            apartment_links_by_person.setdefault(link.persona_id, []).append(
                link.apartamento
            )

    rows = []
    for obj in items:
        row = {
            'item': obj,
            'key': make_object_key(model, obj),
            'links': get_related_links(request.user, slug, obj, request),
        }
        if slug == 'personas' and role_name == 'Vigilante':
            row['apartamentos'] = apartment_links_by_person.get(obj.pk, [])
        if slug == 'visitas':
            row['visita_estado_display'] = display_visit_status(obj)
        rows.append(row)

    return rows, resident_groups, states
