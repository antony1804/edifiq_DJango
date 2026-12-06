from django.utils import timezone
from apps.core.models import Usuario
from apps.recibos.models import Recibo
from apps.reservas.models import Reserva
from apps.residentes.models import ApartamentoPersona
from apps.visitas.models import Visita
from apps.core.servicios.notificaciones.eventos import RECEIPT_CREATED, RESERVATION_APPROVED, RESERVATION_NOT_CONFIRMED, USER_VALIDATED, VISIT_ARRIVED


def _apartment_label(apartment):
    return (
        f'{apartment.torre.nombre_torre} - {apartment.numero_apartamento}'
    )


def _format_datetime(value):
    if timezone.is_aware(value):
        value = timezone.localtime(value)
    return value.strftime('%d/%m/%Y %I:%M %p')


def _resident_recipients(apartment_id):
    links = (
        ApartamentoPersona.objects.filter(
            apartamento_id=apartment_id,
            fecha_salida__isnull=True,
            persona__activo=True,
        )
        .select_related('persona')
        .order_by('persona__id_persona')
    )
    people = []
    seen_people = set()
    for link in links:
        if link.persona_id not in seen_people:
            people.append(link.persona)
            seen_people.add(link.persona_id)
    return people


def _notification_content(event, object_id):
    if event == USER_VALIDATED:
        user = Usuario.objects.select_related('persona', 'rol').get(pk=object_id)
        person = user.persona
        recipients = [person]
        subject = 'Tu cuenta EDIFIQ ya está activa'
        heading = 'Tu cuenta ha sido validada'
        intro = (
            'El Administrador aprobó tu registro. Ya puedes iniciar sesión '
            'y utilizar EDIFIQ.'
        )
        details = [
            ('Usuario', user.username),
            ('Rol asignado', user.rol.nombre),
            ('Estado', user.estado_usuario.nombre),
            ('Fecha de validación', _format_datetime(user.fecha_actualizacion)),
        ]
        closing = 'Ingresa a EDIFIQ con tu nombre de usuario y contraseña.'
    elif event == VISIT_ARRIVED:
        visit = (
            Visita.objects.select_related(
                'tipo_visita',
                'tipo_documento',
                'estado_visita',
                'apartamento__torre',
            )
            .get(pk=object_id)
        )
        recipients = _resident_recipients(visit.apartamento_id)
        apartment = _apartment_label(visit.apartamento)
        subject = f'Visita registrada en portería: {apartment}'
        heading = 'Tienes una visita en portería'
        intro = (
            'El personal de portería registró una visita para tu apartamento. '
            'La visita está pendiente de autorización.'
        )
        details = [
            ('Apartamento', apartment),
            ('Visitante', visit.nombre_visitante),
            ('Tipo de visita', visit.tipo_visita.nombre),
            (
                'Documento',
                f'{visit.tipo_documento.abreviatura} {visit.documento_visitante}',
            ),
            ('Motivo', visit.motivo_visita or 'No especificado'),
            ('Hora registrada', _format_datetime(visit.fecha_ingreso)),
            ('Estado', 'Pendiente de autorización'),
        ]
        closing = 'Ingresa a EDIFIQ para revisar y autorizar esta visita.'
    elif event == RECEIPT_CREATED:
        receipt = (
            Recibo.objects.select_related(
                'tipo_servicio',
                'estado_recibo',
                'apartamento__torre',
            )
            .get(pk=object_id)
        )
        recipients = _resident_recipients(receipt.apartamento_id)
        apartment = _apartment_label(receipt.apartamento)
        details = [
            ('Apartamento', apartment),
            ('Servicio', receipt.tipo_servicio.nombre),
            ('Periodo', receipt.periodo),
            ('Fecha de llegada', receipt.fecha_emision.strftime('%d/%m/%Y')),
            ('Estado', receipt.estado_recibo.nombre),
        ]
        subject = f'Nuevo recibo de {receipt.tipo_servicio.nombre}: {receipt.periodo}'
        heading = 'Tienes un nuevo recibo'
        intro = (
            'Se registró un recibo para tu apartamento. Consulta el detalle '
            'en EDIFIQ y marca el recibo como pagado cuando realices el pago.'
        )
        closing = 'Ingresa al módulo Recibos de EDIFIQ para consultar el estado de tu recibo.'
    elif event in (RESERVATION_APPROVED, RESERVATION_NOT_CONFIRMED):
        reservation = (
            Reserva.objects.select_related(
                'zona',
                'estado_reserva',
                'apartamento__torre',
            )
            .get(pk=object_id)
        )
        recipients = _resident_recipients(reservation.apartamento_id)
        apartment = _apartment_label(reservation.apartamento)
        details = [
            ('Apartamento', apartment),
            ('Zona común', reservation.zona.nombre),
            ('Fecha', reservation.fecha_reserva.strftime('%d/%m/%Y')),
            (
                'Horario',
                f'{reservation.hora_inicio.strftime("%H:%M")} - '
                f'{reservation.hora_fin.strftime("%H:%M")}',
            ),
            ('Invitados', str(reservation.cantidad_invitados or 0)),
            ('Estado', reservation.estado_reserva.nombre),
        ]
        if event == RESERVATION_APPROVED:
            subject = f'Reserva confirmada: {reservation.zona.nombre}'
            heading = 'Tu reserva fue confirmada'
            intro = (
                'El Administrador aprobó el agendamiento de la zona común '
                'para el horario indicado.'
            )
            closing = (
                'La zona común quedó reservada para tu apartamento. '
                'Consulta las normas de uso antes de asistir.'
            )
        else:
            subject = f'Solicitud no confirmada: {reservation.zona.nombre}'
            heading = 'Tu solicitud de reserva no fue confirmada'
            intro = (
                'El Administrador canceló la solicitud mientras aún estaba '
                'pendiente. La zona común no quedó reservada.'
            )
            closing = (
                'Si aún necesitas la zona común, puedes crear una nueva '
                'solicitud desde el módulo Reservas de EDIFIQ.'
            )
    else:
        raise ValueError(f'Evento de correo no reconocido: {event}')

    return {
        'subject': subject,
        'heading': heading,
        'intro': intro,
        'details': details,
        'closing': closing,
        'recipients': recipients,
    }
