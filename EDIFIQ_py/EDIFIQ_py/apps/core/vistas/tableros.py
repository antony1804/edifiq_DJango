from apps.core.vistas.comunes import MODULES, allowed, context, role_required_view, scoped
from django.shortcuts import render
from django.utils import timezone
from apps.paquetes.models import Paquete
from apps.recibos.models import Recibo
from apps.reservas.models import Reserva
from apps.visitas.models import Visita
from apps.core.seguridad.acceso import login_required


def _dashboard_impl(request, role_slug):
    denied = role_required_view(request, role_slug)
    if denied:
        return denied
    counts = {}
    for slug in ('personas', 'residentes', 'visitas', 'paquetes', 'reservas', 'recibos'):
        if allowed(request.user, slug, 'ver'):
            counts[slug] = scoped(request.user, slug, MODULES[slug][1].objects.all()).count()
    recent = []
    for slug in ('visitas', 'paquetes', 'reservas'):
        if allowed(request.user, slug, 'ver'):
            recent.extend([{'module': MODULES[slug][0], 'text': str(o), 'id': getattr(o, 'pk', None)} for o in scoped(request.user, slug, MODULES[slug][1].objects.all()).order_by('-pk')[:5]])
    today = timezone.localdate()
    alerts = []
    if role_slug == 'administrador':
        if allowed(request.user, 'visitas', 'ver'):
            alerts.append(('Visitas pendientes', scoped(request.user, 'visitas', Visita.objects.filter(autorizada=False, estado_visita__nombre='Pendiente')).count()))
        if allowed(request.user, 'paquetes', 'ver'):
            alerts.append(('Paquetes por entregar', scoped(request.user, 'paquetes', Paquete.objects.filter(estado_paquete__nombre='Recibido')).count()))
        if allowed(request.user, 'recibos', 'ver'):
            alerts.append(('Recibos pendientes', scoped(request.user, 'recibos', Recibo.objects.filter(estado_recibo__nombre='Pendiente')).count()))
        if allowed(request.user, 'reservas', 'ver'):
            alerts.append(('Reservas del día', scoped(request.user, 'reservas', Reserva.objects.filter(fecha_reserva=today)).count()))
    elif role_slug == 'vigilante':
        if allowed(request.user, 'visitas', 'ver'):
            alerts.append(('Visitas hoy', scoped(request.user, 'visitas', Visita.objects.filter(fecha_ingreso__date=today)).count()))
            alerts.append(('Visitas pendientes', scoped(request.user, 'visitas', Visita.objects.filter(estado_visita__nombre='Pendiente')).count()))
        if allowed(request.user, 'paquetes', 'ver'):
            alerts.append(('Paquetes por entregar', scoped(request.user, 'paquetes', Paquete.objects.filter(estado_paquete__nombre='Recibido')).count()))
        if allowed(request.user, 'recibos', 'ver'):
            alerts.append(('Recibos pagados', scoped(request.user, 'recibos', Recibo.objects.filter(estado_recibo__nombre='Pagado')).count()))
    elif role_slug == 'residente':
        if allowed(request.user, 'paquetes', 'ver'):
            alerts.append(('Paquetes pendientes', scoped(request.user, 'paquetes', Paquete.objects.filter(estado_paquete__nombre='Recibido')).count()))
        if allowed(request.user, 'recibos', 'ver'):
            alerts.append(('Recibos pendientes', scoped(request.user, 'recibos', Recibo.objects.filter(estado_recibo__nombre='Pendiente')).count()))
        if allowed(request.user, 'reservas', 'ver'):
            alerts.append(('Mis reservas (hoy en adelante)', scoped(request.user, 'reservas', Reserva.objects.filter(fecha_reserva__gte=today)).exclude(estado_reserva__nombre='Cancelada').count()))
        if allowed(request.user, 'visitas', 'ver'):
            alerts.append(('Visitas pendientes', scoped(request.user, 'visitas', Visita.objects.filter(autorizada=False, estado_visita__nombre='Pendiente')).count()))
    else:
        if allowed(request.user, 'visitas', 'ver'):
            alerts.append(('Visitas pendientes', scoped(request.user, 'visitas', Visita.objects.filter(autorizada=False, estado_visita__nombre='Pendiente')).count()))
    ctx = {**context(request), 'counts': counts, 'recent': recent[:10], 'alerts': alerts, 'role_slug': role_slug}
    return render(request, f'dashboards/{role_slug}.html', ctx)


@login_required
def dashboard_administrador(request):
    return _dashboard_impl(request, 'administrador')


@login_required
def dashboard_vigilante(request):
    return _dashboard_impl(request, 'vigilante')


@login_required
def dashboard_residente(request):
    return _dashboard_impl(request, 'residente')
