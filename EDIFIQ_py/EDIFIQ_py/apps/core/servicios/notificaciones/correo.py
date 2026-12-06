import logging
from threading import Thread
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import EmailValidator
from django.db import close_old_connections, transaction
from django.template.loader import render_to_string
from apps.core.models import Usuario
from apps.recibos.models import Recibo
from apps.reservas.models import Reserva
from apps.visitas.models import Visita
from apps.core.servicios.notificaciones.contenido import _notification_content
from apps.core.servicios.notificaciones.eventos import _EVENTS, RECEIPT_CREATED, RESERVATION_APPROVED, RESERVATION_NOT_CONFIRMED, USER_VALIDATED, VISIT_ARRIVED


def schedule_email_notification(event, object_id):
    if event not in _EVENTS:
        raise ValueError(f'Evento de correo no reconocido: {event}')
    transaction.on_commit(lambda: dispatch_email_notification(event, object_id))


def schedule_user_validated_email(user_id):
    schedule_email_notification(USER_VALIDATED, user_id)


def schedule_visit_arrived_email(visit_id):
    schedule_email_notification(VISIT_ARRIVED, visit_id)


def schedule_receipt_created_email(receipt_id):
    schedule_email_notification(RECEIPT_CREATED, receipt_id)


def schedule_reservation_approved_email(reservation_id):
    schedule_email_notification(RESERVATION_APPROVED, reservation_id)


def schedule_reservation_not_confirmed_email(reservation_id):
    schedule_email_notification(RESERVATION_NOT_CONFIRMED, reservation_id)


def dispatch_email_notification(event, object_id):
    try:
        Thread(
            target=_send_email_notification_in_thread,
            args=(event, object_id),
            name=f'email-{event}-{object_id}',
            daemon=True,
        ).start()
    except Exception:
        logger.exception(
            'No se pudo iniciar el envío de correo (%s, registro %s)',
            event,
            object_id,
        )


def _send_email_notification_in_thread(event, object_id):
    close_old_connections()
    try:
        send_email_notification(event, object_id)
    except Exception:
        logger.exception(
            'Falló la notificación por correo (%s, registro %s)',
            event,
            object_id,
        )
    finally:
        close_old_connections()


def send_email_notification(event, object_id):
    try:
        content = _notification_content(event, object_id)
    except (Usuario.DoesNotExist, Recibo.DoesNotExist, Reserva.DoesNotExist, Visita.DoesNotExist):
        logger.error(
            'No se encontró el registro para la notificación (%s, registro %s)',
            event,
            object_id,
        )
        return

    sent_addresses = set()
    for person in content['recipients']:
        email = (person.correo or '').strip()
        if not email:
            continue
        try:
            EmailValidator()(email)
        except ValidationError:
            logger.info(
                'Se omite correo inválido de la persona %s para la notificación %s',
                person.pk,
                event,
            )
            continue
        address_key = email.casefold()
        if address_key in sent_addresses:
            continue
        sent_addresses.add(address_key)

        name = (person.nombres or '').strip() or 'residente'
        text_body = '\n'.join([
            'EDIFIQ | Gestión residencial',
            '',
            f'Hola {name},',
            '',
            content['heading'],
            '',
            content['intro'],
            '',
            *[f'{label}: {value}' for label, value in content['details']],
            '',
            content['closing'],
            '',
            'Este es un mensaje automático de EDIFIQ.',
        ])
        html_body = render_to_string(
            'emails/resident_notification.html',
            {
                **content,
                'recipient_name': name,
            },
        )
        try:
            message = EmailMultiAlternatives(
                subject=content['subject'],
                body=text_body,
                to=[email],
            )
            message.attach_alternative(html_body, 'text/html')
            message.send(fail_silently=False)
        except Exception:
            logger.exception(
                'Falló el envío de correo para la persona %s (%s, registro %s)',
                person.pk,
                event,
                object_id,
            )


logger = logging.getLogger(__name__)
