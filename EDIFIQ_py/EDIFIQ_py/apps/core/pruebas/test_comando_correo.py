from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings


class ProbarCorreoCommandTests(SimpleTestCase):
    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        EMAIL_HOST='smtp.example.test',
        EMAIL_PORT=587,
        EMAIL_USE_TLS=True,
        EMAIL_USE_SSL=False,
        EMAIL_HOST_USER='smtp-user',
        EMAIL_HOST_PASSWORD='do-not-print-this',
        DEFAULT_FROM_EMAIL='EDIFIQ <no-reply@example.test>',
    )
    def test_informa_configuracion_sin_mostrar_la_clave_y_envia_un_correo(self):
        output = StringIO()

        call_command(
            'probar_correo',
            'destino@example.test',
            stdout=output,
        )

        self.assertIn('smtp.example.test:587', output.getvalue())
        self.assertIn('Autenticación SMTP: configurada', output.getvalue())
        self.assertNotIn('do-not-print-this', output.getvalue())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['destino@example.test'])

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend',
        DEFAULT_FROM_EMAIL='EDIFIQ <no-reply@example.test>',
    )
    def test_advierte_que_el_backend_de_consola_no_entrega_el_correo(self):
        output = StringIO()

        call_command(
            'probar_correo',
            'destino@example.test',
            stdout=output,
        )

        self.assertIn('no entrega correos', output.getvalue())
        self.assertIn('se imprimió en la terminal', output.getvalue())

    def test_rechaza_destinatario_invalido(self):
        with self.assertRaises(CommandError):
            call_command('probar_correo', 'correo-invalido')
