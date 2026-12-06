from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.core.models import EstadoUsuario, Rol, TipoDocumento, TipoResidente, Usuario
from apps.core.seguridad.autenticacion_esquema import check_schema_password, set_schema_password
from apps.personas.models import Persona
from apps.residentes.models import Apartamento, ApartamentoPersona, Torre

from apps.recuperacion.models import SolicitudRecuperacion
from apps.recuperacion.servicios.contrasenas import generar_contrasena_para_solicitud


class RecuperacionContrasenaTests(TestCase):
    def setUp(self):
        self.tipo_documento = TipoDocumento.objects.create(
            nombre='Cédula de ciudadanía',
            abreviatura='CC',
        )
        self.estado_activo = EstadoUsuario.objects.create(nombre='Activo')
        self.rol_admin = Rol.objects.create(nombre='Administrador')
        self.tipo_propietario = TipoResidente.objects.create(nombre='Propietario')
        torre = Torre.objects.create(nombre_torre='Torre recuperación')
        self.apartamento = Apartamento.objects.create(
            torre=torre,
            numero_apartamento='101',
            piso=1,
        )
        self.persona = Persona.objects.create(
            tipo_documento=self.tipo_documento,
            numero_documento='1234567890',
            nombres='Ana María',
            apellidos='Gómez Pérez',
            telefono='3001234567',
            correo='ana@example.com',
            activo=True,
        )
        ApartamentoPersona.objects.create(
            persona=self.persona,
            apartamento=self.apartamento,
            tipo_residente=self.tipo_propietario,
            fecha_ingreso=timezone.localdate(),
        )
        self.usuario = Usuario.objects.create(
            username='ana.gomez',
            password=set_schema_password('ClaveInicial123!'),
            estado_usuario=self.estado_activo,
            persona=self.persona,
            rol=self.rol_admin,
        )
        self.solicitud_datos = {
            'username': 'ana.gomez',
            'numero_documento': '1234567890',
            'apartamento': str(self.apartamento.pk),
            'correo': 'ANA@example.com',
        }

    def iniciar_sesion_como(self, usuario):
        session = self.client.session
        session['_schema_user_id'] = usuario.pk
        session.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

    def test_solicitud_publica_guarda_datos_sin_indicar_si_la_cuenta_coincide(self):
        response = self.client.get('/recuperar-contrasena/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.context['form'].fields),
            {'username', 'numero_documento', 'apartamento', 'correo'},
        )

        response = self.client.post(
            '/recuperar-contrasena/',
            self.solicitud_datos,
        )

        self.assertEqual(response.status_code, 302)
        solicitud = SolicitudRecuperacion.objects.get()
        self.assertEqual(solicitud.usuario_id, self.usuario.pk)
        self.assertEqual(solicitud.apartamento_id, self.apartamento.pk)
        self.assertEqual(solicitud.correo, 'ana@example.com')
        self.assertEqual(solicitud.nombres, self.persona.nombres)
        self.assertEqual(solicitud.apellidos, self.persona.apellidos)
        self.assertEqual(solicitud.tipo_documento, 'CC - Cédula de ciudadanía')

    def test_solicitud_no_coincidente_muestra_la_misma_confirmacion_generica(self):
        response = self.client.post(
            '/recuperar-contrasena/',
            {**self.solicitud_datos, 'username': 'usuario_inexistente'},
            follow=True,
        )

        self.assertContains(response, 'Tu solicitud fue enviada')
        self.assertIsNone(SolicitudRecuperacion.objects.get().usuario_id)

    def test_generar_contrasena_revalida_vinculo_y_guarda_solo_el_hash(self):
        solicitud = SolicitudRecuperacion.objects.create(
            **self._datos_solicitud_persistidos(),
            usuario_id=self.usuario.pk,
        )

        generated_at = timezone.now()
        with patch(
            'apps.recuperacion.servicios.contrasenas.timezone.now',
            return_value=generated_at,
        ):
            usuario, temporary_password, expiration = (
                generar_contrasena_para_solicitud(solicitud)
            )

        self.assertTrue(check_schema_password(temporary_password, usuario.password))
        self.assertEqual(len(temporary_password), 16)
        self.assertEqual(expiration, generated_at + timedelta(hours=24))
        solicitud.refresh_from_db()
        persisted_values = [
            getattr(solicitud, field.name)
            for field in solicitud._meta.concrete_fields
        ]
        self.assertNotIn(temporary_password, persisted_values)
        self.assertEqual(solicitud.contrasena_expira, expiration)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_correo_temporal_incluye_clave_y_fecha_de_vencimiento(self):
        from apps.recuperacion.servicios.notificaciones_correo import _send_email

        expiration = timezone.now() + timedelta(hours=24)
        _send_email(
            'ana@example.com',
            self.usuario.username,
            'ClaveTemporal123!',
            expiration,
        )

        message = mail.outbox[0]
        self.assertIn('ClaveTemporal123!', message.body)
        self.assertIn('ClaveTemporal123!', message.alternatives[0][0])
        self.assertIn(
            timezone.localtime(expiration).strftime('%d/%m/%Y %H:%M'),
            message.body,
        )

    def test_no_genera_contrasena_si_el_vinculo_al_apartamento_ya_no_esta_vigente(self):
        solicitud = SolicitudRecuperacion.objects.create(
            **self._datos_solicitud_persistidos(),
            usuario_id=self.usuario.pk,
        )
        ApartamentoPersona.objects.filter(
            persona=self.persona,
            apartamento=self.apartamento,
        ).update(fecha_salida=timezone.localdate())

        with self.assertRaisesMessage(ValueError, 'No se puede generar'):
            generar_contrasena_para_solicitud(solicitud)

        self.usuario.refresh_from_db()
        self.assertTrue(check_schema_password('ClaveInicial123!', self.usuario.password))

    @patch('apps.recuperacion.views.schedule_temporary_password_email')
    def test_administrador_genera_correo_y_cierra_sesiones_previas(self, schedule_email):
        solicitud = SolicitudRecuperacion.objects.create(
            **self._datos_solicitud_persistidos(),
            usuario_id=self.usuario.pk,
        )
        self.iniciar_sesion_como(self.usuario)

        response = self.client.get('/administrador/modulo/usuarios/recuperacion/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['role'], 'Administrador')
        self.assertContains(response, 'Todos los usuarios')
        self.assertContains(response, 'Validar usuarios')
        self.assertContains(response, 'Recuperación de contraseñas')
        self.assertContains(response, 'href="/administrador/modulo/usuarios/?vista=todos"')
        self.assertContains(response, 'href="/administrador/modulo/usuarios/?vista=validar"')
        self.assertContains(response, 'Generar contraseña')

        response = self.client.post(
            f'/administrador/modulo/usuarios/recuperacion/{solicitud.pk}/generar/'
        )

        self.assertEqual(response.status_code, 302)
        schedule_email.assert_called_once()
        sent_password = schedule_email.call_args.kwargs['temporary_password']
        self.usuario.refresh_from_db()
        self.assertTrue(check_schema_password(sent_password, self.usuario.password))

        response = self.client.get('/administrador/')
        self.assertRedirects(response, '/login/', fetch_redirect_response=False)
        response = self.client.post('/login/', {
            'username': self.usuario.username,
            'password': sent_password,
        })
        self.assertRedirects(response, '/perfil/', fetch_redirect_response=False)

    def test_usuario_no_administrador_no_puede_ver_solicitudes(self):
        rol_residente = Rol.objects.create(nombre='Residente')
        persona_residente = Persona.objects.create(
            tipo_documento=self.tipo_documento,
            numero_documento='9876543210',
            nombres='Residente',
            apellidos='Prueba',
            correo='residente@example.com',
            activo=True,
        )
        residente = Usuario.objects.create(
            username='residente_test',
            password=set_schema_password('ClaveInicial123!'),
            estado_usuario=self.estado_activo,
            persona=persona_residente,
            rol=rol_residente,
        )
        self.iniciar_sesion_como(residente)

        response = self.client.get('/administrador/modulo/usuarios/recuperacion/')

        self.assertEqual(response.status_code, 403)

    def test_contrasena_temporal_exige_cambio_antes_de_acceder_a_modulos(self):
        solicitud = SolicitudRecuperacion.objects.create(
            **self._datos_solicitud_persistidos(),
            usuario_id=self.usuario.pk,
        )
        _usuario, temporary_password, _expiration = (
            generar_contrasena_para_solicitud(solicitud)
        )

        response = self.client.post('/login/', {
            'username': self.usuario.username,
            'password': temporary_password,
        })

        self.assertRedirects(response, '/perfil/', fetch_redirect_response=False)
        self.assertRedirects(
            self.client.get('/administrador/'),
            '/perfil/',
            fetch_redirect_response=False,
        )
        self.assertContains(self.client.get('/perfil/'), 'Debes cambiar tu contraseña temporal')

        response = self.client.post('/perfil/', {
            'tipo_documento': str(self.tipo_documento.pk),
            'numero_documento': self.persona.numero_documento,
            'nombres': self.persona.nombres,
            'apellidos': self.persona.apellidos,
            'telefono': self.persona.telefono,
            'correo': self.persona.correo,
            'current_password': temporary_password,
            'new_password': 'NuevaClaveSegura456!',
            'confirm_new_password': 'NuevaClaveSegura456!',
        })

        self.assertEqual(response.status_code, 302)
        self.usuario.refresh_from_db()
        solicitud.refresh_from_db()
        self.assertTrue(check_schema_password('NuevaClaveSegura456!', self.usuario.password))
        self.assertIsNotNone(solicitud.completada_en)
        self.assertEqual(self.client.get('/administrador/').status_code, 200)

    def test_contrasena_temporal_vencida_no_permite_iniciar_sesion(self):
        solicitud = SolicitudRecuperacion.objects.create(
            **self._datos_solicitud_persistidos(),
            usuario_id=self.usuario.pk,
        )
        _usuario, temporary_password, _expiration = (
            generar_contrasena_para_solicitud(solicitud)
        )
        SolicitudRecuperacion.objects.filter(pk=solicitud.pk).update(
            contrasena_expira=timezone.now() - timedelta(seconds=1),
        )

        response = self.client.post('/login/', {
            'username': self.usuario.username,
            'password': temporary_password,
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'La contraseña temporal venció')

    def _datos_solicitud_persistidos(self):
        return {
            'username': self.usuario.username,
            'tipo_documento': 'CC - Cédula de ciudadanía',
            'numero_documento': self.persona.numero_documento,
            'nombres': self.persona.nombres,
            'apellidos': self.persona.apellidos,
            'apartamento': 'Torre recuperación - 101',
            'apartamento_id': self.apartamento.pk,
            'correo': self.persona.correo,
        }
