import logging
from threading import Thread

from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import EmailValidator
from django.db import close_old_connections, transaction
from django.template.loader import render_to_string
from django.utils import timezone

from apps.paquetes.models import Paquete
from apps.residentes.models import ApartamentoPersona

logger = logging.getLogger(__name__)


def schedule_package_received_email(package_id, *, created, previous_status, current_status):
    current_is_received = (current_status or '').strip().casefold() == 'recibido'
    previous_was_received = (previous_status or '').strip().casefold() == 'recibido'
    if not current_is_received or (not created and previous_was_received):
        return False

    transaction.on_commit(lambda: dispatch_package_received_email(package_id))
    return True


def schedule_package_delivered_email(package_id, *, previous_status, current_status):
    current_is_delivered = (current_status or '').strip().casefold() == 'entregado'
    previous_was_delivered = (previous_status or '').strip().casefold() == 'entregado'
    if not current_is_delivered or previous_was_delivered:
        return False

    transaction.on_commit(lambda: dispatch_package_delivered_email(package_id))
    return True


def dispatch_package_received_email(package_id):
    try:
        Thread(
            target=_send_package_received_emails_in_thread,
            args=(package_id,),
            name=f'package-email-{package_id}',
            daemon=True,
        ).start()
    except Exception:
        logger.exception('No se pudo iniciar el envío de correo para el paquete %s', package_id)


def dispatch_package_delivered_email(package_id):
    try:
        Thread(
            target=_send_package_delivered_email_in_thread,
            args=(package_id,),
            name=f'package-delivered-email-{package_id}',
            daemon=True,
        ).start()
    except Exception:
        logger.exception(
            'No se pudo iniciar el correo de entrega del paquete %s',
            package_id,
        )


def _send_package_received_emails_in_thread(package_id):
    close_old_connections()
    try:
        send_package_received_emails(package_id)
    finally:
        close_old_connections()


def _send_package_delivered_email_in_thread(package_id):
    close_old_connections()
    try:
        send_package_delivered_email(package_id)
    finally:
        close_old_connections()


def _format_datetime(value):
    if timezone.is_aware(value):
        value = timezone.localtime(value)
    return value.strftime('%d/%m/%Y %I:%M %p')


def _send_package_email(person, package_id, *, subject, heading, intro, details, closing):
    email = (person.correo or '').strip()
    if not email:
        return
    try:
        EmailValidator()(email)
    except ValidationError:
        logger.info(
            'Se omite correo inválido de la persona %s para el paquete %s',
            person.pk,
            package_id,
        )
        return

    name = (person.nombres or '').strip() or 'residente'
    body = '\n'.join([
        'EDIFIQ | Gestión residencial',
        '',
        f'Hola {name},',
        '',
        heading,
        '',
        intro,
        '',
        *[f'{label}: {value}' for label, value in details],
        '',
        closing,
        '',
        'Este es un mensaje automático de EDIFIQ.',
    ])
    try:
        html_body = render_to_string(
            'emails/resident_notification.html',
            {
                'subject': subject,
                'heading': heading,
                'intro': intro,
                'details': details,
                'closing': closing,
                'recipient_name': name,
            },
        )
        message = EmailMultiAlternatives(
            subject=subject,
            body=body,
            to=[email],
        )
        message.attach_alternative(html_body, 'text/html')
        message.send(fail_silently=False)
    except Exception:
        logger.exception(
            'Falló el correo del paquete %s para la persona %s',
            package_id,
            person.pk,
        )


def send_package_received_emails(package_id):
    try:
        try:
            package = (
                Paquete.objects.select_related('apartamento__torre')
                .get(pk=package_id)
            )
        except Paquete.DoesNotExist:
            logger.error('No se encontró el paquete %s para enviar la notificación', package_id)
            return

        subject = (
            f'Llegó un paquete para tu apartamento '
            f'{package.apartamento.torre.nombre_torre}-{package.apartamento.numero_apartamento}'
        )
        apartment = (
            f'{package.apartamento.torre.nombre_torre} - '
            f'{package.apartamento.numero_apartamento}'
        )
        links = (
            ApartamentoPersona.objects.filter(
                apartamento_id=package.apartamento_id,
                fecha_salida__isnull=True,
                persona__activo=True,
            )
            .select_related('persona')
            .order_by('persona__id_persona')
        )
        sent_addresses = set()
        for link in links:
            person = link.persona
            email = (person.correo or '').strip()
            if not email:
                continue

            address_key = email.casefold()
            if address_key in sent_addresses:
                continue
            sent_addresses.add(address_key)

            _send_package_email(
                person,
                package_id,
                subject=subject,
                heading='Tienes un nuevo paquete en portería',
                intro=(
                    'El personal de portería registró un paquete para tu '
                    'apartamento. Puedes coordinar su recogida con la administración.'
                ),
                details=[
                    ('Apartamento', apartment),
                    ('Descripción', package.descripcion),
                    ('Remitente', package.remitente),
                    ('Fecha y hora de recepción', _format_datetime(package.fecha_recepcion)),
                    ('Estado', package.estado_paquete.nombre),
                ],
                closing=(
                    'Cuando recojas el paquete, verifica que corresponda a la '
                    'descripción indicada.'
                ),
            )
    except Exception:
        logger.exception('Falló la notificación del paquete %s', package_id)


def send_package_delivered_email(package_id):
    try:
        try:
            package = (
                Paquete.objects.select_related(
                    'apartamento__torre',
                    'estado_paquete',
                    'persona',
                )
                .get(pk=package_id)
            )
        except Paquete.DoesNotExist:
            logger.error(
                'No se encontró el paquete %s para notificar su entrega',
                package_id,
            )
            return

        if not package.persona_id:
            logger.warning(
                'El paquete %s figura entregado sin una persona receptora',
                package_id,
            )
            return

        apartment = (
            f'{package.apartamento.torre.nombre_torre} - '
            f'{package.apartamento.numero_apartamento}'
        )
        _send_package_email(
            package.persona,
            package_id,
            subject=f'Paquete entregado en {apartment}',
            heading='Tu paquete fue entregado',
            intro=(
                'Portería registró la entrega del paquete a la persona indicada '
                'a continuación.'
            ),
            details=[
                ('Apartamento', apartment),
                ('Descripción', package.descripcion),
                ('Remitente', package.remitente),
                ('Persona que recibió', str(package.persona)),
                ('Fecha y hora de recepción', _format_datetime(package.fecha_recepcion)),
                ('Fecha y hora de entrega', _format_datetime(package.fecha_entrega)),
                ('Estado', package.estado_paquete.nombre),
            ],
            closing=(
                'Si no reconoces esta entrega, comunícate con la administración '
                'de tu edificio.'
            ),
        )
    except Exception:
        logger.exception(
            'Falló la notificación de entrega del paquete %s',
            package_id,
        )
