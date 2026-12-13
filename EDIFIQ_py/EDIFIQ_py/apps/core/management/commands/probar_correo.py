from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import EmailValidator


class Command(BaseCommand):
    help = 'Envía un correo de prueba usando la configuración actual de Django.'

    def add_arguments(self, parser):
        parser.add_argument('destinatario')

    def handle(self, *args, **options):
        recipient = options['destinatario'].strip()
        try:
            EmailValidator()(recipient)
        except ValidationError as exc:
            raise CommandError(f'El destinatario no es un correo válido: {exc}')

        self.stdout.write(f'Backend: {settings.EMAIL_BACKEND}')
        self.stdout.write(
            f'Servidor: {settings.EMAIL_HOST or "(no configurado)"}:{settings.EMAIL_PORT}'
        )
        self.stdout.write(
            'Seguridad SMTP: '
            f'{"SSL" if settings.EMAIL_USE_SSL else "TLS" if settings.EMAIL_USE_TLS else "ninguna"}'
        )
        self.stdout.write(
            'Autenticación SMTP: '
            f'{"configurada" if settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD else "sin configurar"}'
        )
        self.stdout.write(f'Remitente: {settings.DEFAULT_FROM_EMAIL}')
        if settings.EMAIL_BACKEND == 'django.core.mail.backends.console.EmailBackend':
            self.stdout.write(self.style.WARNING(
                'El backend de consola no entrega correos; solo imprime el mensaje en esta terminal.'
            ))

        try:
            sent = send_mail(
                'Prueba de correo EDIFIQ',
                'Este es un correo de prueba enviado con la configuración actual de Django.',
                None,
                [recipient],
                fail_silently=False,
            )
        except Exception as exc:
            raise CommandError(f'No se pudo enviar el correo: {exc}') from exc

        if sent != 1:
            raise CommandError('El backend no confirmó el envío del correo.')
        if settings.EMAIL_BACKEND == 'django.core.mail.backends.console.EmailBackend':
            self.stdout.write(self.style.SUCCESS(
                f'El mensaje de prueba para {recipient} se imprimió en la terminal.'
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                f'El servidor aceptó el correo de prueba para {recipient}.'
            ))
