from apps.core.models import Usuario as UsuarioEsquema
from apps.paquetes.models import Paquete
from apps.personas.models import Persona
from apps.recibos.models import Recibo
from apps.reservas.models import Reserva, ZonaComun
from apps.residentes.models import Apartamento, ApartamentoPersona, Torre
from apps.visitas.models import Visita


ROLE_NAMESPACES = ('administrador', 'residente', 'vigilante')


MODULES = {
    'personas': ('Personas', Persona),
    'residentes': ('Residentes', ApartamentoPersona),
    'residentes_apartamentos': ('Residentes / Apartamentos', ApartamentoPersona),
    'torres': ('Torres', Torre),
    'apartamentos': ('Apartamentos', Apartamento),
    'visitas': ('Visitas', Visita),
    'paquetes': ('Paquetes', Paquete),
    'recibos': ('Recibos', Recibo),
    'zonas': ('Zonas comunes', ZonaComun),
    'reservas': ('Reservas', Reserva),
    'usuarios': ('Usuarios', UsuarioEsquema),
}


SEARCH = {
    'personas': ['nombres', 'apellidos', 'numero_documento', 'correo'],
    'residentes': [
        'persona__nombres', 'persona__apellidos', 'persona__numero_documento',
        'persona__telefono', 'persona__correo', 'apartamento__numero_apartamento',
        'apartamento__torre__nombre_torre', 'tipo_residente__nombre',
    ],
    'residentes_apartamentos': ['persona__nombres', 'persona__apellidos', 'persona__numero_documento', 'apartamento__numero_apartamento', 'apartamento__torre__nombre_torre', 'tipo_residente__nombre'],
    'torres': ['nombre_torre'],
    'apartamentos': ['numero_apartamento', 'torre__nombre_torre'],
    'visitas': ['nombre_visitante', 'documento_visitante', 'tipo_visita__nombre', 'estado_visita__nombre'],
    'paquetes': ['remitente', 'descripcion', 'estado_paquete__nombre'],
    'recibos': [
        'tipo_servicio__nombre', 'periodo', 'estado_recibo__nombre',
        'apartamento__numero_apartamento', 'apartamento__torre__nombre_torre',
    ],
    'zonas': ['nombre', 'descripcion'],
    'reservas': [
        'zona__nombre', 'estado_reserva__nombre',
        'apartamento__numero_apartamento', 'apartamento__torre__nombre_torre',
    ],
    'usuarios': [
        'username', 'persona__nombres', 'persona__apellidos',
        'persona__numero_documento', 'persona__correo', 'rol__nombre',
        'estado_usuario__nombre',
    ],
}


STATUS = {
    'visitas': 'estado_visita__nombre',
    'paquetes': 'estado_paquete__nombre',
    'recibos': 'estado_recibo__nombre',
    'reservas': 'estado_reserva__nombre',
}


RELATED = {
    'personas': [('residentes', 'Vínculos', 'persona'), ('usuarios', 'Usuario', 'persona')],
    'torres': [('apartamentos', 'Apartamentos', 'torre')],
    'apartamentos': [('residentes', 'Residentes', 'apartamento'), ('visitas', 'Visitas', 'apartamento'), ('paquetes', 'Paquetes', 'apartamento'), ('reservas', 'Reservas', 'apartamento'), ('recibos', 'Recibos', 'apartamento')],
    'zonas': [('reservas', 'Reservas', 'zona')],
    'residentes': [('personas', 'Persona', 'persona'), ('apartamentos', 'Apartamento', 'apartamento')],
    'residentes_apartamentos': [('personas', 'Persona', 'persona'), ('apartamentos', 'Apartamento', 'apartamento')],
    'visitas': [('apartamentos', 'Apartamento', 'apartamento')],
    'paquetes': [('apartamentos', 'Apartamento', 'apartamento')],
    'recibos': [('apartamentos', 'Apartamento', 'apartamento')],
    'reservas': [('apartamentos', 'Apartamento', 'apartamento'), ('zonas', 'Zona común', 'zona')],
    'usuarios': [('personas', 'Persona', 'persona')],
}


FILTERS = {
    'personas': ('pk',),
    'residentes': ('persona', 'apartamento'),
    'residentes_apartamentos': ('persona', 'apartamento'),
    'usuarios': ('persona',),
    'apartamentos': ('torre',),
    'visitas': ('apartamento',),
    'paquetes': ('apartamento',),
    'recibos': ('apartamento',),
    'reservas': ('apartamento', 'zona'),
}


VISIT_STATUS_FILTERS = (
    ('pendiente', 'Pendiente por autorizar'),
    ('autorizada', 'Autorizada'),
    ('finalizada', 'Finalizada'),
    ('cancelada', 'Cancelada'),
)
