from apps.core.vistas import *
from apps.core.vistas import __all__ as _vistas_all, registrar_usuario

registro_view = registrar_usuario

__all__ = [*_vistas_all, 'registro_view']
