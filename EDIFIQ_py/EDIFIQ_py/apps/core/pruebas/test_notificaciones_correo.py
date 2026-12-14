from datetime import date, time, timedelta
from unittest.mock import patch

from django.conf import settings
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.core.servicios.notificaciones.correo import (
    RECEIPT_CREATED,
    RESERVATION_APPROVED,
    RESERVATION_NOT_CONFIRMED,
    USER_VALIDATED,
    VISIT_ARRIVED,
    send_email_notification,
)
from apps.core.models import (
    EstadoRecibo,
    EstadoReserva,
    EstadoUsuario,
    EstadoVisita,
    Rol,
    TipoDocumento,
    TipoResidente,
    TipoServicio,
    TipoVisita,
    Usuario,
)
from apps.core.seguridad.autenticacion_esquema import set_schema_password
from apps.personas.models import Persona
from apps.recibos.models import Recibo
from apps.reservas.models import Reserva, ZonaComun
from apps.residentes.models import Apartamento, ApartamentoPersona, Torre
from apps.visitas.models import Visita


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    DEFAULT_FROM_EMAIL='pruebas@example.test',
)
class NotificacionesCorreoTests(TestCase):
    def setUp(self):
        self.tipo_documento = TipoDocumento.objects.create(
            nombre='Cédula',
            abreviatura='CC',
        )
        self.tipo_residente = TipoResidente.objects.create(nombre='Propietario')
        self.tipo_visita = TipoVisita.objects.create(nombre='Familiar')
        self.servicio = TipoServicio.objects.create(nombre='Agua')
        self.estado_usuario_activo = EstadoUsuario.objects.create(nombre='Activo')
        self.estado_usuario_pendiente = EstadoUsuario.objects.create(
            nombre='Pendiente de validación'
        )
        self.estado_visita = EstadoVisita.objects.create(nombre='Pendiente')
        self.estado_recibo_pendiente = EstadoRecibo.objects.create(nombre='Pendiente')
        self.estado_recibo_pagado = EstadoRecibo.objects.create(nombre='Pagado')
        self.estado_reserva_pendiente = EstadoReserva.objects.create(nombre='Pendiente')
        self.estado_reserva_aprobada = EstadoReserva.objects.create(nombre='Aprobada')
        self.estado_reserva_cancelada = EstadoReserva.objects.create(nombre='Cancelada')
        self.rol_admin = Rol.objects.create(nombre='Administrador')
        self.rol_residente = Rol.objects.create(nombre='Residente')
        self.torre = Torre.objects.create(nombre_torre='Torre Correo')
        self.apartamento = Apartamento.objects.create(
            torre=self.torre,
            numero_apartamento='301',
            piso=3,
        )
        self.zona = ZonaComun.objects.create(
            nombre='Salón social',
            descripcion='Zona de prueba',
        )
        self.persona_residente = Persona.objects.create(
            tipo_documento=self.tipo_documento,
            numero_documento='300000001',
            nombres='Ana María',
            apellidos='Residente',
            correo='ana@example.test',
        )
        self.persona_admin = Persona.objects.create(
            tipo_documento=self.tipo_documento,
            numero_documento='300000002',
            nombres='Administrador',
            apellidos='EDIFIQ',
            correo='admin@example.test',
        )
        self.residente = Usuario.objects.create(
            username='ana_residente',
            password=set_schema_password('prueba-segura-123'),
            estado_usuario=self.estado_usuario_activo,
            persona=self.persona_residente,
            rol=self.rol_residente,
        )
        self.admin = Usuario.objects.create(
            username='admin_correo',
            password=set_schema_password('prueba-segura-123'),
            estado_usuario=self.estado_usuario_activo,
            persona=self.persona_admin,
            rol=self.rol_admin,
        )
        ApartamentoPersona.objects.create(
            persona=self.persona_residente,
            apartamento=self.apartamento,
            tipo_residente=self.tipo_residente,
            fecha_ingreso=date(2025, 1, 1),
        )

    def login_schema_user(self, usuario):
        session = self.client.session
        session['_schema_user_id'] = usuario.pk
        session.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

    def crear_recibo(self, estado=None):
        return Recibo.objects.create(
            tipo_servicio=self.servicio,
            periodo='2026-11',
            fecha_emision=date(2026, 11, 1),
            estado_recibo=estado or self.estado_recibo_pendiente,
            apartamento=self.apartamento,
        )

    def crear_reserva(self, estado=None):
        return Reserva.objects.create(
            fecha_reserva=date.today() + timedelta(days=5),
            hora_inicio=time(10, 0),
            hora_fin=time(11, 0),
            cantidad_invitados=3,
            estado_reserva=estado or self.estado_reserva_pendiente,
            zona=self.zona,
            apartamento=self.apartamento,
        )

    def test_correos_incluyen_detalles_y_version_html_para_los_cinco_eventos(self):
        persona_pendiente = Persona.objects.create(
            tipo_documento=self.tipo_documento,
            numero_documento='300000004',
            nombres='Nuevo',
            apellidos='Usuario',
            correo='nuevo@example.test',
        )
        user_pendiente = Usuario.objects.create(
            username='cuenta_nueva',
            password=set_schema_password('prueba-segura-123'),
            estado_usuario=self.estado_usuario_activo,
            persona=persona_pendiente,
            rol=self.rol_residente,
        )
        visita = Visita.objects.create(
            tipo_visita=self.tipo_visita,
            tipo_documento=self.tipo_documento,
            nombre_visitante='Carlos Visitante',
            documento_visitante='12345678',
            motivo_visita='Visita familiar',
            fecha_ingreso=timezone.now(),
            estado_visita=self.estado_visita,
            apartamento=self.apartamento,
        )
        recibo_nuevo = self.crear_recibo()
        reserva_aprobada = self.crear_reserva(self.estado_reserva_aprobada)
        reserva_no_confirmada = self.crear_reserva(self.estado_reserva_cancelada)

        for event, object_id in (
            (USER_VALIDATED, user_pendiente.pk),
            (VISIT_ARRIVED, visita.pk),
            (RECEIPT_CREATED, recibo_nuevo.pk),
            (RESERVATION_APPROVED, reserva_aprobada.pk),
            (RESERVATION_NOT_CONFIRMED, reserva_no_confirmada.pk),
        ):
            send_email_notification(event, object_id)

        self.assertEqual(len(mail.outbox), 5)
        bodies = [message.body for message in mail.outbox]
        self.assertIn('cuenta_nueva', bodies[0])
        self.assertIn('Carlos Visitante', bodies[1])
        self.assertIn('12345678', bodies[1])
        self.assertIn('Torre Correo - 301', bodies[2])
        self.assertIn('Fecha de llegada', bodies[2])
        self.assertIn('Pendiente', bodies[2])
        self.assertNotIn('Valor', bodies[2])
        self.assertNotIn('Vencimiento', bodies[2])
        self.assertNotIn('comprobante', bodies[2].lower())
        self.assertIn('Salón social', bodies[3])
        self.assertIn('no quedó reservada', bodies[4])
        self.assertEqual(mail.outbox[0].to, ['nuevo@example.test'])
        for message in mail.outbox[1:]:
            self.assertEqual(message.to, ['ana@example.test'])
            self.assertEqual(message.alternatives[0][1], 'text/html')
            self.assertIn('EDIFIQ', message.alternatives[0][0])
        self.assertEqual(mail.outbox[0].alternatives[0][1], 'text/html')
        self.assertIn('EDIFIQ', mail.outbox[0].alternatives[0][0])

    def test_validar_usuario_programa_correo_al_confirmar_el_cambio(self):
        person = Persona.objects.create(
            tipo_documento=self.tipo_documento,
            numero_documento='300000003',
            nombres='Nuevo',
            apellidos='Usuario',
            correo='nuevo@example.test',
        )
        pending_user = Usuario.objects.create(
            username='nuevo_usuario',
            password=set_schema_password('prueba-segura-123'),
            estado_usuario=self.estado_usuario_pendiente,
            persona=person,
            rol=self.rol_residente,
        )
        self.login_schema_user(self.admin)

        with patch(
            'apps.core.servicios.notificaciones.correo.dispatch_email_notification'
        ) as dispatch:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(
                    f'/administrador/modulo/usuarios/{pending_user.pk}/validar/'
                )

        self.assertEqual(response.status_code, 302)
        pending_user.refresh_from_db()
        self.assertEqual(pending_user.estado_usuario, self.estado_usuario_activo)
        dispatch.assert_called_once_with(USER_VALIDATED, pending_user.pk)

    def test_registros_de_porteria_y_recibos_programan_sus_notificaciones(self):
        self.login_schema_user(self.admin)
        fecha_visita = timezone.localtime(timezone.now()).strftime('%Y-%m-%dT%H:%M')
        with patch(
            'apps.core.servicios.notificaciones.correo.dispatch_email_notification'
        ) as dispatch:
            with self.captureOnCommitCallbacks(execute=True):
                visita_response = self.client.post(
                    '/administrador/modulo/visitas/nuevo/?modal=1',
                    {
                        'modal': '1',
                        'tipo_visita': str(self.tipo_visita.pk),
                        'tipo_documento': str(self.tipo_documento.pk),
                        'nombre_visitante': 'Visita de prueba',
                        'documento_visitante': '12345678',
                        'motivo_visita': 'Reunión',
                        'apartamento': str(self.apartamento.pk),
                        'fecha_ingreso': fecha_visita,
                        'fecha_salida': '',
                    },
                )
            self.assertEqual(visita_response.status_code, 302)
            visita = Visita.objects.get(nombre_visitante='Visita de prueba')
            dispatch.assert_called_once_with(VISIT_ARRIVED, visita.pk)

            dispatch.reset_mock()
            self.login_schema_user(self.residente)
            with self.captureOnCommitCallbacks(execute=True):
                visita_residente_response = self.client.post(
                    '/residente/modulo/visitas/nuevo/?modal=1',
                    {
                        'modal': '1',
                        'tipo_visita': str(self.tipo_visita.pk),
                        'tipo_documento': str(self.tipo_documento.pk),
                        'nombre_visitante': 'Visita preautorizada',
                        'documento_visitante': '87654321',
                        'motivo_visita': 'Visita programada',
                        'apartamento': str(self.apartamento.pk),
                        'fecha_ingreso': fecha_visita,
                        'fecha_salida': '',
                    },
                )
            self.assertEqual(visita_residente_response.status_code, 302)
            dispatch.assert_not_called()

            self.login_schema_user(self.admin)
            with self.captureOnCommitCallbacks(execute=True):
                recibo_response = self.client.post(
                    '/administrador/modulo/recibos/nuevo/?modal=1',
                    {
                        'modal': '1',
                        'tipo_servicio': str(self.servicio.pk),
                        'apartamento': str(self.apartamento.pk),
                        'periodo': '2026-11',
                        'fecha_emision': timezone.localdate().isoformat(),
                    },
                )
            self.assertEqual(recibo_response.status_code, 302)
            recibo = Recibo.objects.get()
            dispatch.assert_called_once_with(RECEIPT_CREATED, recibo.pk)

    def test_reservas_programan_notificacion_al_aprobar_o_cancelar_pendiente(self):
        self.login_schema_user(self.admin)
        aprobada = self.crear_reserva()
        with patch(
            'apps.core.servicios.notificaciones.correo.dispatch_email_notification'
        ) as dispatch:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(
                    f'/administrador/modulo/reservas/{aprobada.pk}/aprobar-reserva/'
                )
        self.assertEqual(response.status_code, 302)
        dispatch.assert_called_once_with(RESERVATION_APPROVED, aprobada.pk)

        pendiente = self.crear_reserva()
        with patch(
            'apps.core.servicios.notificaciones.correo.dispatch_email_notification'
        ) as dispatch:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(
                    f'/administrador/modulo/reservas/{pendiente.pk}/cancelar-reserva/'
                )
        self.assertEqual(response.status_code, 302)
        dispatch.assert_called_once_with(RESERVATION_NOT_CONFIRMED, pendiente.pk)

    def test_cancelar_reserva_aprobada_no_envia_correo_de_no_confirmacion(self):
        self.login_schema_user(self.admin)
        reserva = self.crear_reserva(self.estado_reserva_aprobada)
        with patch(
            'apps.core.servicios.notificaciones.correo.dispatch_email_notification'
        ) as dispatch:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(
                    f'/administrador/modulo/reservas/{reserva.pk}/cancelar-reserva/'
                )
        self.assertEqual(response.status_code, 302)
        dispatch.assert_not_called()
