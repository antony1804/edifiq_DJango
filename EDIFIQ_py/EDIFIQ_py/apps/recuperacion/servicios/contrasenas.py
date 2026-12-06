import secrets
import string
from datetime import timedelta

from django.utils import timezone

from apps.core.models import Usuario
from apps.core.seguridad.autenticacion_esquema import set_schema_password
from apps.residentes.models import Apartamento, ApartamentoPersona

from apps.recuperacion.models import SolicitudRecuperacion

TEMPORARY_PASSWORD_TTL = timedelta(hours=24)
_PASSWORD_GROUPS = (
    string.ascii_lowercase,
    string.ascii_uppercase,
    string.digits,
    '!@#$%&*?',
)


def generar_contrasena_temporal(longitud=16):
    caracteres = [
        secrets.choice(group)
        for group in _PASSWORD_GROUPS
    ]
    todos = ''.join(_PASSWORD_GROUPS)
    caracteres.extend(
        secrets.choice(todos)
        for _ in range(longitud - len(caracteres))
    )
    secrets.SystemRandom().shuffle(caracteres)
    return ''.join(caracteres)


def solicitud_temporal_vigente(usuario_id):
    return (
        SolicitudRecuperacion.objects.filter(
            usuario_id=usuario_id,
            contrasena_expira__isnull=False,
            completada_en__isnull=True,
        )
        .order_by('-fecha_solicitud')
        .first()
    )


def generar_contrasena_para_solicitud(solicitud):
    if not solicitud.usuario_id:
        raise ValueError(
            'Los datos de la solicitud no coinciden con una cuenta activa.'
        )

    usuario = Usuario.objects.select_related(
        'persona',
        'persona__tipo_documento',
        'estado_usuario',
    ).filter(
        pk=solicitud.usuario_id,
        estado_usuario__nombre__iexact='Activo',
        persona__activo=True,
    ).first()
    apartamento = Apartamento.objects.filter(
        pk=solicitud.apartamento_id,
        activo=True,
    ).first()
    vinculo_vigente = (
        apartamento
        and ApartamentoPersona.objects.filter(
            persona_id=usuario.persona_id if usuario else None,
            apartamento_id=solicitud.apartamento_id,
            fecha_salida__isnull=True,
        ).exists()
    )
    if (
        not usuario
        or not apartamento
        or not vinculo_vigente
        or not _solicitud_coincide_con_usuario(solicitud, usuario, apartamento)
    ):
        raise ValueError(
            'Los datos ya no coinciden con una cuenta activa. '
            'No se puede generar la contraseña.'
        )

    password = generar_contrasena_temporal()
    now = timezone.now()
    expiration = now + TEMPORARY_PASSWORD_TTL

    SolicitudRecuperacion.objects.filter(
        usuario_id=usuario.pk,
        contrasena_expira__isnull=False,
        completada_en__isnull=True,
    ).exclude(pk=solicitud.pk).update(completada_en=now)

    usuario.password = set_schema_password(password)
    usuario.save(update_fields=['password', 'fecha_actualizacion'])
    solicitud.contrasena_expira = expiration
    solicitud.completada_en = None
    solicitud.save(update_fields=['contrasena_expira', 'completada_en'])
    return usuario, password, expiration


def _solicitud_coincide_con_usuario(solicitud, usuario, apartamento):
    persona = usuario.persona
    if not persona or not persona.tipo_documento:
        return False
    tipo_documento = persona.tipo_documento
    label_documento = (
        f'{tipo_documento.abreviatura} - {tipo_documento.nombre}'
        if tipo_documento.abreviatura
        else tipo_documento.nombre
    )
    return (
        usuario.username.casefold() == solicitud.username.casefold()
        and (persona.numero_documento or '') == solicitud.numero_documento
        and (persona.nombres or '').casefold() == solicitud.nombres.casefold()
        and (persona.apellidos or '').casefold() == solicitud.apellidos.casefold()
        and (persona.correo or '').strip().casefold() == solicitud.correo.casefold()
        and label_documento.casefold() == solicitud.tipo_documento.casefold()
        and solicitud.apartamento.casefold()
        == f'{apartamento.torre.nombre_torre} - {apartamento.numero_apartamento}'.casefold()
    )
