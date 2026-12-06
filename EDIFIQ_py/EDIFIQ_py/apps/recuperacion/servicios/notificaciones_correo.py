import logging
from threading import Thread

from django.core.mail import EmailMultiAlternatives
from django.db import close_old_connections, transaction
from django.template.loader import render_to_string
from django.utils import timezone

logger = logging.getLogger(__name__)


def schedule_temporary_password_email(
    *,
    request_id,
    recipient,
    username,
    temporary_password,
    expires_at,
):
    transaction.on_commit(
        lambda: _dispatch_email(
            request_id,
            recipient,
            username,
            temporary_password,
            expires_at,
        )
    )


def _dispatch_email(request_id, recipient, username, temporary_password, expires_at):
    try:
        Thread(
            target=_send_email_in_thread,
            args=(request_id, recipient, username, temporary_password, expires_at),
            name=f'password-recovery-{request_id}',
            daemon=True,
        ).start()
    except Exception:
        logger.exception(
            'No se pudo iniciar el correo de recuperación para la solicitud %s',
            request_id,
        )


def _send_email_in_thread(
    request_id,
    recipient,
    username,
    temporary_password,
    expires_at,
):
    close_old_connections()
    try:
        _send_email(recipient, username, temporary_password, expires_at)
    except Exception:
        logger.exception(
            'Falló el correo de recuperación para la solicitud %s',
            request_id,
        )
    finally:
        close_old_connections()


def _send_email(recipient, username, temporary_password, expires_at):
    expiration = timezone.localtime(expires_at)
    context = {
        'username': username,
        'temporary_password': temporary_password,
        'expires_at': expiration,
    }
    text_body = '\n'.join([
        'EDIFIQ | Recuperación de contraseña',
        '',
        f'Hola {username},',
        '',
        'El administrador generó una contraseña temporal para tu cuenta.',
        f'Contraseña temporal: {temporary_password}',
        f'Vence: {expiration:%d/%m/%Y %H:%M} (hora de Colombia).',
        '',
        'Inicia sesión antes del vencimiento y cambia inmediatamente la contraseña.',
        'La contraseña temporal dejará de funcionar después de 24 horas.',
        '',
        'Este es un mensaje automático de EDIFIQ.',
    ])
    html_body = render_to_string(
        'emails/password_recovery.html',
        context,
    )
    message = EmailMultiAlternatives(
        subject='Contraseña temporal para tu cuenta EDIFIQ',
        body=text_body,
        to=[recipient],
    )
    message.attach_alternative(html_body, 'text/html')
    message.send(fail_silently=False)
