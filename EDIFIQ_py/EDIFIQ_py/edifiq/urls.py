from django.urls import include, path

from apps.core import views
from apps.recuperacion import views as recovery_views


def _build_role_patterns(namespace, dashboard_view, role_routes=()):
    shared_routes = [
        ('modulo/<slug:slug>/', views.module_view, 'module'),
        ('modulo/<slug:slug>/nuevo/', views.create_view, 'create'),
        ('modulo/<slug:slug>/<str:pk>/editar/', views.edit_view, 'edit'),
        ('modulo/<slug:slug>/<str:pk>/toggle-estado/', views.toggle_estado_view, 'toggle_estado'),
        ('modulo/<slug:slug>/<str:pk>/salida/', views.asignacion_salida_view, 'asignacion_salida'),
        ('modulo/<slug:slug>/<str:pk>/reasignar/', views.asignacion_reasignar_view, 'asignacion_reasignar'),
        ('modulo/<slug:slug>/<str:pk>/entregar/', views.paquete_entregar_view, 'paquete_entregar'),
        ('modulo/<slug:slug>/<str:pk>/autorizar-visita/', views.visita_autorizar_view, 'visita_autorizar'),
        ('modulo/<slug:slug>/<str:pk>/finalizar-visita/', views.visita_finalizar_view, 'visita_finalizar'),
        ('modulo/<slug:slug>/<str:pk>/cancelar-visita/', views.visita_cancelar_view, 'visita_cancelar'),
        ('modulo/<slug:slug>/<str:pk>/eliminar/', views.delete_view, 'delete'),
        ('modulo/<slug:slug>/reporte.pdf', views.reporte_pdf, 'reporte_pdf'),
        ('apartamentos/<int:pk>/', views.apartamento_detalle, 'apartamento_detalle'),
        ('apartamentos/<int:pk>/info-modal/', views.apartamento_ver_modal, 'apartamento_ver_modal'),
        ('torres/generacion-masiva/', views.torre_masiva, 'torre_masiva'),
    ]
    routes = [('', dashboard_view, 'dashboard'), *role_routes, *shared_routes]
    return ([path(route, view, name=name) for route, view, name in routes], namespace)


admin_routes = [
    ('modulo/personas/carga-masiva/', views.carga_masiva_personas_view, 'carga_masiva_personas'),
    ('modulo/apartamentos/carga-masiva/', views.carga_masiva_apartamentos_view, 'carga_masiva_apartamentos'),
    ('modulo/personas/plantilla.xlsx', views.plantilla_personas_view, 'plantilla_personas'),
    ('modulo/apartamentos/plantilla.xlsx', views.plantilla_apartamentos_view, 'plantilla_apartamentos'),
    ('modulo/recibos/masivo/', views.recibos_masivos_view, 'recibos_masivos'),
    ('modulo/usuarios/<int:pk>/validar/', views.usuario_validar_view, 'usuario_validar'),
    ('modulo/usuarios/<int:pk>/bloquear/', views.usuario_bloquear_view, 'usuario_bloquear'),
    ('modulo/usuarios/recuperacion/', recovery_views.solicitudes_recuperacion, 'solicitudes_recuperacion'),
    (
        'modulo/usuarios/recuperacion/<int:solicitud_id>/eliminar/',
        recovery_views.eliminar_solicitud_recuperacion,
        'eliminar_solicitud_recuperacion',
    ),
    (
        'modulo/usuarios/recuperacion/<int:solicitud_id>/generar/',
        recovery_views.generar_contrasena_recuperacion,
        'generar_contrasena_recuperacion',
    ),
    ('modulo/<slug:slug>/<str:pk>/aprobar-reserva/', views.reserva_aprobar_view, 'reserva_aprobar'),
    ('modulo/<slug:slug>/<str:pk>/cancelar-reserva/', views.reserva_cancelar_view, 'reserva_cancelar'),
]

role_patterns_admin = _build_role_patterns(
    'administrador',
    views.dashboard_administrador,
    admin_routes,
)
role_patterns_vigilante = _build_role_patterns(
    'vigilante',
    views.dashboard_vigilante,
    [('modulo/recibos/masivo/', views.recibos_masivos_view, 'recibos_masivos')],
)
role_patterns_residente = _build_role_patterns(
    'residente',
    views.dashboard_residente,
    [
        ('modulo/recibos/<int:pk>/pagar/', views.recibo_pagar_view, 'recibo_pagar'),
        ('modulo/<slug:slug>/<str:pk>/cancelar-reserva/', views.reserva_cancelar_view, 'reserva_cancelar'),
    ],
)

urlpatterns = [
    path('', views.home_view, name='home'),
    path('login/', views.login_view, name='login'),
    path('registro/', views.registrar_usuario, name='registro'),
    path(
        'recuperar-contrasena/',
        recovery_views.solicitar_recuperacion,
        name='recuperar_contrasena',
    ),
    path('salir/', views.logout_view, name='logout'),
    path('perfil/', views.perfil_view, name='perfil'),

    path('administrador/', include(role_patterns_admin, namespace='administrador')),
    path('vigilante/', include(role_patterns_vigilante, namespace='vigilante')),
    path('residente/', include(role_patterns_residente, namespace='residente')),

    path('dashboard/', views.dashboard_redirect, name='dashboard'),
    path('torres/generacion-masiva/', views.dashboard_redirect, name='torre_masiva'),
    path('apartamentos/<int:pk>/', views.apartamento_detalle_redirect, name='apartamento_detalle'),
    path('apartamentos/<int:pk>/info-modal/', views.apartamento_ver_modal_redirect, name='apartamento_ver_modal'),
    path('modulo/<slug:slug>/reporte.pdf', views.reporte_redirect, name='reporte_pdf'),
    path('modulo/<slug:slug>/', views.module_redirect, name='module'),
    path('modulo/<slug:slug>/nuevo/', views.create_redirect, name='create'),
    path('modulo/<slug:slug>/<str:pk>/editar/', views.edit_redirect, name='edit'),
    path('modulo/<slug:slug>/<str:pk>/toggle-estado/', views.toggle_estado_redirect, name='toggle_estado'),
    path('modulo/<slug:slug>/<str:pk>/salida/', views.asignacion_salida_redirect, name='asignacion_salida'),
    path('modulo/<slug:slug>/<str:pk>/reasignar/', views.asignacion_reasignar_redirect, name='asignacion_reasignar'),
    path('modulo/<slug:slug>/<str:pk>/entregar/', views.paquete_entregar_redirect, name='paquete_entregar'),
    path('modulo/<slug:slug>/<str:pk>/autorizar-visita/', views.visita_autorizar_redirect, name='visita_autorizar'),
    path('modulo/<slug:slug>/<str:pk>/finalizar-visita/', views.visita_finalizar_redirect, name='visita_finalizar'),
    path('modulo/<slug:slug>/<str:pk>/cancelar-visita/', views.visita_cancelar_redirect, name='visita_cancelar'),
    path('modulo/<slug:slug>/<str:pk>/aprobar-reserva/', views.reserva_aprobar_redirect, name='reserva_aprobar'),
    path('modulo/<slug:slug>/<str:pk>/cancelar-reserva/', views.reserva_cancelar_redirect, name='reserva_cancelar'),
    path('modulo/<slug:slug>/<str:pk>/eliminar/', views.delete_redirect, name='delete'),
]
