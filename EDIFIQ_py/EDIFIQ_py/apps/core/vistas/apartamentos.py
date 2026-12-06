from apps.core.vistas.comunes import allowed, context, role_required_view, rurl, scoped
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from urllib.parse import urlencode
from apps.paquetes.models import Paquete
from apps.recibos.models import Recibo
from apps.reservas.models import Reserva
from apps.residentes.models import Apartamento, ApartamentoPersona, Torre
from apps.visitas.models import Visita
from apps.core.seguridad.acceso import has_action, login_required
from apps.core.forms import TorreMasivaForm


@login_required
def apartamento_detalle(request, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if not allowed(request.user, 'apartamentos', 'ver'):
        return HttpResponseForbidden('Sin permiso para consultar apartamentos')
    apartamento = get_object_or_404(scoped(request.user, 'apartamentos', Apartamento.objects.select_related('torre')), pk=pk)
    sections = []
    for slug, title, model in (
        ('residentes', 'Vínculos (residentes)', ApartamentoPersona),
        ('visitas', 'Visitas', Visita),
        ('paquetes', 'Paquetes', Paquete),
        ('reservas', 'Reservas', Reserva),
        ('recibos', 'Recibos', Recibo),
    ):
        if not allowed(request.user, slug, 'ver'):
            continue
        qs = scoped(request.user, slug, model.objects.filter(apartamento_id=apartamento.pk))
        url = rurl(request, 'module', slug=slug) + '?' + urlencode({'apartamento': apartamento.pk})
        create_url = rurl(request, 'create', slug=slug) + '?' + urlencode({'apartamento': apartamento.pk})
        sections.append({
            'slug': slug, 'title': title, 'count': qs.count(),
            'items': list(qs[:10]),
            'url': url,
            'can_create': allowed(request.user, slug, 'crear'),
            'create_url': create_url,
        })
    return render(request, 'apartamento_detalle.html', {
        **context(request), 'apartamento': apartamento, 'sections': sections,
        'can_edit': allowed(request.user, 'apartamentos', 'editar'),
    })


@login_required
def apartamento_ver_modal(request, pk):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if not allowed(request.user, 'apartamentos', 'ver'):
        return HttpResponseForbidden('Sin permiso para consultar apartamentos')
    apartamento = get_object_or_404(
        scoped(request.user, 'apartamentos', Apartamento.objects.select_related('torre')),
        pk=pk,
    )
    vinculos = list(
        ApartamentoPersona.objects.filter(apartamento_id=apartamento.pk, fecha_salida__isnull=True)
        .select_related('persona', 'persona__tipo_documento', 'tipo_residente')
        .order_by('tipo_residente__nombre', 'persona__apellidos', 'persona__nombres')
    )
    residentes = [v for v in vinculos if (getattr(getattr(v, 'tipo_residente', None), 'nombre', '') or '').strip().lower() != 'familiar']
    familiares = [v for v in vinculos if (getattr(getattr(v, 'tipo_residente', None), 'nombre', '') or '').strip().lower() == 'familiar']
    estado_asignacion = 'Asignado' if vinculos else 'No asignado'
    return render(request, 'apartamentos/ver_modal.html', {
        **context(request),
        'apartamento': apartamento,
        'estado_asignacion': estado_asignacion,
        'residentes_vinculos': residentes,
        'familiares_vinculos': familiares,
    })


@login_required
def torre_masiva(request):
    denied = role_required_view(request, request.resolver_match.namespace)
    if denied:
        return denied
    if not has_action(request.user, 'torre_masiva'):
        return HttpResponseForbidden('Sin permiso')
    modal = request.GET.get('modal') == '1' or request.POST.get('modal') == '1'
    form = TorreMasivaForm(request.POST or None)
    template = 'torres/masiva_modal_form.html' if modal else 'torre_masiva.html'
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            torre, _ = Torre.objects.get_or_create(nombre_torre=d['nombre_torre'])
            created = 0
            for piso in range(d['primer_piso'], d['primer_piso'] + d['pisos']):
                for num in range(1, d['apartamentos_por_piso'] + 1):
                    numero = f"{piso}{num:02d}"
                    apt, new = Apartamento.objects.get_or_create(torre=torre, numero_apartamento=numero, defaults={'piso': piso})
                    if apt.piso != piso:
                        form.add_error(None, f'Conflicto: el apartamento {numero} ya existe en otro piso.')
                        transaction.set_rollback(True)
                        resp = render(request, template, {**context(request), 'form': form, 'modal_torre': modal})
                        if modal:
                            resp.status_code = 400
                        return resp
                    created += int(new)
        messages.success(request, f'Torre {torre.nombre_torre}: {created} apartamentos nuevos; los existentes se conservaron.')
        return redirect(f"{request.resolver_match.namespace}:module", slug='apartamentos')
    resp = render(request, template, {**context(request), 'form': form, 'modal_torre': modal})
    if modal and request.method == 'POST':
        resp.status_code = 400
    return resp
