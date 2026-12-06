from apps.core.models import Usuario
from apps.paquetes.models import Paquete
from apps.personas.models import Persona
from apps.recibos.models import Recibo
from apps.reservas.models import Reserva
from apps.residentes.models import Apartamento, ApartamentoPersona, Torre
from apps.visitas.models import Visita

from .acceso import LoginForm
from .apartamentos import ApartamentoForm
from .asignaciones import (
    ApartamentoPersonaForm,
    AsignacionResidenteForm,
    ReasignacionResidenteForm,
)
from .base import StyledForm, apartamentos_asignados_activos
from .cuentas import UsuarioForm
from .paquetes import PaqueteEntregaForm, PaqueteForm
from .personas import FamiliarForm, PersonaForm
from .perfil import PerfilCuentaForm, PerfilForm
from .recibos import ReciboForm, RecibosMasivosForm
from .reservas import ReservaForm, reserva_tiene_conflicto_aprobado
from .torres import TorreForm, TorreMasivaForm
from .visitas import VisitaForm


def form_for(model):
    special = {
        Persona: PersonaForm,
        Torre: TorreForm,
        Apartamento: ApartamentoForm,
        ApartamentoPersona: ApartamentoPersonaForm,
        Reserva: ReservaForm,
        Visita: VisitaForm,
        Paquete: PaqueteForm,
        Recibo: ReciboForm,
        Usuario: UsuarioForm,
    }
    if model in special:
        return special[model]
    meta = type('Meta', (), {'model': model, 'fields': '__all__'})
    return type(model.__name__ + 'Form', (StyledForm,), {'Meta': meta})


__all__ = [
    'ApartamentoForm',
    'ApartamentoPersonaForm',
    'AsignacionResidenteForm',
    'FamiliarForm',
    'LoginForm',
    'PaqueteEntregaForm',
    'PaqueteForm',
    'PerfilCuentaForm',
    'PerfilForm',
    'PersonaForm',
    'ReciboForm',
    'RecibosMasivosForm',
    'ReasignacionResidenteForm',
    'ReservaForm',
    'StyledForm',
    'TorreForm',
    'TorreMasivaForm',
    'UsuarioForm',
    'VisitaForm',
    'apartamentos_asignados_activos',
    'form_for',
    'reserva_tiene_conflicto_aprobado',
]