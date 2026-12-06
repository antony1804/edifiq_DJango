from django.db.models import Q
from django.shortcuts import render

from apps.residentes.models import ApartamentoPersona


def render_mi_apartamento(
    request,
    *,
    page_context,
    object_key,
    can_edit_familiares,
    can_delete_familiares,
):
    persona_id = getattr(request.user, 'persona_id', None)
    apartment_links = []
    family_links = []
    family_search = request.GET.get('qf', '').strip()[:100]

    if persona_id:
        apartment_links = list(
            ApartamentoPersona.objects.filter(
                persona_id=persona_id,
                fecha_salida__isnull=True,
            )
            .select_related('apartamento', 'apartamento__torre', 'tipo_residente')
            .order_by(
                'apartamento__torre__nombre_torre',
                'apartamento__numero_apartamento',
            )
        )
        apartment_ids = [link.apartamento_id for link in apartment_links]
        if apartment_ids:
            family_queryset = ApartamentoPersona.objects.filter(
                apartamento_id__in=apartment_ids,
                tipo_residente__nombre='Familiar',
                fecha_salida__isnull=True,
            ).select_related(
                'persona',
                'persona__tipo_documento',
                'tipo_residente',
                'apartamento',
            )
            if family_search:
                family_queryset = family_queryset.filter(
                    Q(persona__numero_documento__icontains=family_search)
                    | Q(persona__nombres__icontains=family_search)
                    | Q(persona__apellidos__icontains=family_search)
                    | Q(persona__telefono__icontains=family_search)
                    | Q(persona__correo__icontains=family_search)
                )
            family_links = list(
                family_queryset.order_by('persona__apellidos', 'persona__nombres')
            )
            for link in family_links:
                link.row_key = object_key(ApartamentoPersona, link)

    return render(
        request,
        'residentes/mi_apartamento.html',
        {
            **page_context,
            'title': 'Mi apartamento',
            'slug': 'apartamentos',
            'vinculos': apartment_links,
            'mis_apartamento_links': apartment_links,
            'familiares': family_links,
            'qf': family_search,
            'can_manage_familiares': (
                can_edit_familiares or can_delete_familiares
            ),
            'can_edit_familiares': can_edit_familiares,
            'can_delete_familiares': can_delete_familiares,
        },
    )
