from django.conf import settings
from django.test import TestCase

from apps.core.forms import PerfilCuentaForm, UsuarioForm
from apps.core.models import EstadoUsuario, Rol, TipoDocumento, Usuario
from apps.core.seguridad.autenticacion_esquema import check_schema_password, set_schema_password
from apps.personas.models import Persona
from apps.usuarios.forms import RegistroCuentaForm


class UsuariosIntegracionTests(TestCase):
    def setUp(self):
        self.tipo_doc = TipoDocumento.objects.create(nombre='CC', abreviatura='CC')
        self.estado = EstadoUsuario.objects.create(nombre='Activo')
        self.estado_inactivo = EstadoUsuario.objects.create(nombre='Inactivo')
        self.estado_pendiente = EstadoUsuario.objects.create(nombre='Pendiente de validación')
        self.rol_admin = Rol.objects.create(nombre='Administrador')
        self.rol_residente = Rol.objects.create(nombre='Residente')
        self.rol_vigilante = Rol.objects.create(nombre='Vigilante')
        self.persona = Persona.objects.create(
            tipo_documento=self.tipo_doc,
            numero_documento='900000001',
            nombres='Ana',
            apellidos='Admin',
            correo='ana@example.com',
            activo=True,
        )
        self.admin_persona = Persona.objects.create(
            tipo_documento=self.tipo_doc,
            numero_documento='900000002',
            nombres='Admin',
            apellidos='Prueba',
            activo=True,
        )
        self.admin = Usuario.objects.create(
            username='admin_usuarios_test',
            password=set_schema_password('ClaveSegura123!'),
            estado_usuario=self.estado,
            persona=self.admin_persona,
            rol=self.rol_admin,
        )

    def login_admin(self):
        self.login_as(self.admin)

    def login_as(self, usuario):
        session = self.client.session
        session['_schema_user_id'] = usuario.pk
        session.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

    def test_contrasena_segura_se_exige_en_registro_creacion_y_cambio(self):
        contrasenas_debiles = ('Abcde!', 'abcdefgh!', 'Abcdefgh')
        persona_admin = self.admin.persona

        for indice, contrasena in enumerate(contrasenas_debiles):
            with self.subTest(contrasena=contrasena):
                registro = RegistroCuentaForm(data={
                    'username': f'cuenta_debil_{indice}',
                    'password1': contrasena,
                    'password2': contrasena,
                })
                self.assertFalse(registro.is_valid())
                self.assertIn('password1', registro.errors)

                creacion_admin = UsuarioForm(data={
                    'username': f'cuenta_admin_debil_{indice}',
                    'password1': contrasena,
                    'password2': contrasena,
                    'estado_usuario': self.estado.pk,
                    'persona': self.persona.pk,
                    'rol': self.rol_residente.pk,
                })
                self.assertFalse(creacion_admin.is_valid())
                self.assertIn('password1', creacion_admin.errors)

                cambio_perfil = PerfilCuentaForm(data={
                    'tipo_documento': persona_admin.tipo_documento_id,
                    'numero_documento': persona_admin.numero_documento,
                    'nombres': persona_admin.nombres,
                    'apellidos': persona_admin.apellidos,
                    'telefono': '',
                    'correo': '',
                    'current_password': 'ClaveSegura123!',
                    'new_password': contrasena,
                    'confirm_new_password': contrasena,
                }, usuario=self.admin)
                self.assertFalse(cambio_perfil.is_valid())
                self.assertIn('new_password', cambio_perfil.errors)

    def registrar_cuenta_publica(self, username='nuevo_residente'):
        persona_data = {
            'action': 'guardar_persona',
            'tipo_documento': str(self.tipo_doc.pk),
            'numero_documento': '900000099',
            'nombres': 'Residente',
            'apellidos': 'Pendiente',
            'telefono': '3001234567',
            'correo': 'nuevo@example.com',
        }
        response = self.client.post('/registro/', persona_data)
        self.assertEqual(response.status_code, 302)
        return self.client.post('/registro/?paso=2', {
            'action': 'crear_cuenta',
            'username': username,
            'password1': 'ClaveSegura123!',
            'password2': 'ClaveSegura123!',
        }, follow=True)

    def test_formulario_usuario_usa_tabla_original(self):
        form = UsuarioForm()
        self.assertIn('persona', form.fields)
        self.assertIn('username', form.fields)
        self.assertIn('rol', form.fields)
        self.assertIn('estado_usuario', form.fields)
        self.assertEqual(form._meta.model, Usuario)

    def test_pagina_principal_muestra_landing_y_login_tiene_ruta_propia(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Gestiona tu conjunto')
        self.assertContains(response, 'href="/login/"')
        self.assertContains(response, 'icons/comunidad.png')
        self.assertContains(response, 'icons/seguridad.png')

        response = self.client.get('/login/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Iniciar sesión')
        self.assertContains(response, 'href="/"')
        self.assertContains(response, 'Volver al inicio')

    def test_ambos_pasos_de_registro_tienen_enlace_para_volver_al_inicio(self):
        response = self.client.get('/registro/')
        self.assertContains(response, 'Volver al inicio')
        self.assertLess(response.content.index(b'auth-back-link'), response.content.index(b'<form'))

        response = self.client.post('/registro/', {
            'action': 'guardar_persona',
            'tipo_documento': str(self.tipo_doc.pk),
            'numero_documento': '900000088',
            'nombres': 'Persona',
            'apellidos': 'Registro',
            'telefono': '3001234567',
            'correo': 'registro@example.com',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/registro/?paso=2')

        response = self.client.get('/registro/?paso=2')
        self.assertContains(response, 'Volver al inicio')
        self.assertLess(response.content.index(b'auth-back-link'), response.content.index(b'<form'))

    def test_formulario_usuario_crea_registro_en_tabla_usuario(self):
        form = UsuarioForm(data={
            'username': 'ana_admin',
            'password1': 'ClaveSegura123!',
            'password2': 'ClaveSegura123!',
            'estado_usuario': self.estado.pk,
            'persona': self.persona.pk,
            'rol': self.rol_admin.pk,
        })
        self.assertTrue(form.is_valid(), form.errors)
        usuario = form.save()
        self.assertEqual(Usuario.objects.filter(pk=usuario.pk, username='ana_admin').count(), 1)
        self.assertEqual(usuario.persona_id, self.persona.pk)
        self.assertEqual(usuario.rol_id, self.rol_admin.pk)
        self.assertTrue(check_schema_password('ClaveSegura123!', usuario.password))

    def test_administrador_puede_crear_usuario_y_el_hash_no_se_expone_en_formulario(self):
        self.login_admin()
        listado = self.client.get('/administrador/modulo/usuarios/')
        self.assertEqual(listado.status_code, 200)
        self.assertContains(listado, 'js-open-usuario-form')
        self.assertContains(listado, 'usuario-form-modal')

        formulario = self.client.get('/administrador/modulo/usuarios/nuevo/?modal=1')

        self.assertEqual(formulario.status_code, 200)
        self.assertContains(formulario, 'class="usuario-form"')
        self.assertContains(formulario, 'CC 900000001')
        self.assertNotContains(formulario, 'name="password"')

        response = self.client.post(
            '/administrador/modulo/usuarios/nuevo/?modal=1',
            {
                'modal': '1',
                'username': 'ana_residente',
                'password1': 'ClaveSegura123!',
                'password2': 'ClaveSegura123!',
                'estado_usuario': self.estado.pk,
                'persona': self.persona.pk,
                'rol': self.rol_residente.pk,
            },
        )

        self.assertEqual(response.status_code, 302)
        usuario = Usuario.objects.get(username='ana_residente')
        self.assertEqual(usuario.persona, self.persona)
        self.assertEqual(usuario.rol, self.rol_residente)
        self.assertTrue(check_schema_password('ClaveSegura123!', usuario.password))

    def test_editar_usuario_conserva_password_si_se_deja_vacio_y_permite_cambiarlo(self):
        usuario = Usuario.objects.create(
            username='ana_residente',
            password=set_schema_password('ClaveSegura123!'),
            estado_usuario=self.estado,
            persona=self.persona,
            rol=self.rol_residente,
        )
        self.login_admin()

        formulario = self.client.get(
            f'/administrador/modulo/usuarios/{usuario.pk}/editar/?modal=1'
        )
        self.assertEqual(formulario.status_code, 200)
        self.assertContains(formulario, 'class="usuario-form"')
        self.assertContains(formulario, 'CC 900000001')
        self.assertNotContains(formulario, usuario.password)

        response = self.client.post(
            f'/administrador/modulo/usuarios/{usuario.pk}/editar/?modal=1',
            {
                'modal': '1',
                'username': 'ana_residente_actualizada',
                'password1': '',
                'password2': '',
                'estado_usuario': self.estado_inactivo.pk,
                'persona': self.persona.pk,
                'rol': self.rol_admin.pk,
            },
        )

        self.assertEqual(response.status_code, 302)
        usuario.refresh_from_db()
        self.assertEqual(usuario.username, 'ana_residente_actualizada')
        self.assertEqual(usuario.estado_usuario, self.estado_inactivo)
        self.assertEqual(usuario.rol, self.rol_admin)
        self.assertTrue(check_schema_password('ClaveSegura123!', usuario.password))

        response = self.client.post(
            f'/administrador/modulo/usuarios/{usuario.pk}/editar/?modal=1',
            {
                'modal': '1',
                'username': usuario.username,
                'password1': 'OtraClave123!',
                'password2': 'OtraClave123!',
                'estado_usuario': self.estado_inactivo.pk,
                'persona': self.persona.pk,
                'rol': self.rol_admin.pk,
            },
        )

        self.assertEqual(response.status_code, 302)
        usuario.refresh_from_db()
        self.assertTrue(check_schema_password('OtraClave123!', usuario.password))
        self.assertFalse(check_schema_password('ClaveSegura123!', usuario.password))

    def test_listado_filtra_por_persona_y_reporte_pdf_usa_campos_del_esquema(self):
        Usuario.objects.create(
            username='ana_residente',
            password=set_schema_password('ClaveSegura123!'),
            estado_usuario=self.estado,
            persona=self.persona,
            rol=self.rol_residente,
        )
        self.login_admin()

        listado = self.client.get(
            '/administrador/modulo/usuarios/',
            {'persona': str(self.persona.pk)},
        )
        self.assertEqual(listado.status_code, 200)
        self.assertEqual(
            [row['item'].username for row in listado.context['rows']],
            ['ana_residente'],
        )

        reporte = self.client.get(
            '/administrador/modulo/usuarios/reporte.pdf',
            {'persona': str(self.persona.pk)},
        )
        self.assertEqual(reporte.status_code, 200)
        self.assertEqual(reporte['Content-Type'], 'application/pdf')

    def test_rechaza_username_duplicado_y_persona_ya_asignada(self):
        Usuario.objects.create(
            username='ana_residente',
            password=set_schema_password('ClaveSegura123!'),
            estado_usuario=self.estado,
            persona=self.persona,
            rol=self.rol_residente,
        )
        self.login_admin()

        response = self.client.post(
            '/administrador/modulo/usuarios/nuevo/?modal=1',
            {
                'modal': '1',
                'username': 'ANA_RESIDENTE',
                'password1': 'ClaveSegura123!',
                'password2': 'ClaveSegura123!',
                'estado_usuario': self.estado.pk,
                'persona': self.admin_persona.pk,
                'rol': self.rol_residente.pk,
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'nombre de usuario ya está en uso', status_code=400)

        response = self.client.post(
            '/administrador/modulo/usuarios/nuevo/?modal=1',
            {
                'modal': '1',
                'username': 'otro_usuario',
                'password1': 'ClaveSegura123!',
                'password2': 'ClaveSegura123!',
                'estado_usuario': self.estado.pk,
                'persona': self.persona.pk,
                'rol': self.rol_residente.pk,
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertTrue(response.context['form'].errors['persona'])

    def test_registro_publico_crea_cuenta_pendiente_y_login_muestra_aviso(self):
        response = self.registrar_cuenta_publica()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'será validada por el administrador dentro de poco')
        usuario = Usuario.objects.get(username='nuevo_residente')
        self.assertEqual(usuario.estado_usuario, self.estado_pendiente)
        self.assertEqual(usuario.rol, self.rol_residente)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

        response = self.client.post('/', {
            'username': 'nuevo_residente',
            'password': 'ClaveSegura123!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Tu cuenta será validada por el administrador dentro de poco')
        self.assertNotIn('_schema_user_id', self.client.session)

    def test_administrador_valida_solicitudes_y_separalas_de_todos_los_usuarios(self):
        response = self.registrar_cuenta_publica()
        self.assertEqual(response.status_code, 200)
        usuario = Usuario.objects.get(username='nuevo_residente')
        self.login_admin()

        todos = self.client.get('/administrador/modulo/usuarios/')
        self.assertEqual(todos.status_code, 200)
        self.assertNotIn(usuario.pk, [row['item'].pk for row in todos.context['rows']])

        pendientes = self.client.get('/administrador/modulo/usuarios/?vista=validar')
        self.assertEqual(pendientes.status_code, 200)
        self.assertEqual([row['item'].pk for row in pendientes.context['rows']], [usuario.pk])
        self.assertContains(pendientes, 'Validar')
        self.assertContains(pendientes, 'Bloquear')
        for heading in (
            'Usuario', 'Tipo documento', 'Número documento', 'Nombres',
            'Apellidos', 'Teléfono', 'Correo', 'Rol', 'Estado', 'Acciones',
        ):
            self.assertContains(pendientes, f'<th>{heading}</th>')
        self.assertRegex(
            pendientes.content.decode(),
            r'<td>CC</td>\s*<td>900000099</td>\s*<td>Residente</td>'
            r'\s*<td>Pendiente</td>\s*<td>3001234567</td>'
            r'\s*<td>nuevo@example\.com</td>',
        )

        response = self.client.post(f'/administrador/modulo/usuarios/{usuario.pk}/validar/')
        self.assertEqual(response.status_code, 302)
        usuario.refresh_from_db()
        self.assertEqual(usuario.estado_usuario, self.estado)

        response = self.client.post(f'/administrador/modulo/usuarios/{usuario.pk}/validar/')
        self.assertEqual(response.status_code, 302)
        self.client.post('/salir/')
        response = self.client.post('/', {
            'username': 'nuevo_residente',
            'password': 'ClaveSegura123!',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response['Location'].startswith('/residente/'))

    def test_bloquear_solicitud_elimina_la_cuenta_y_conserva_persona(self):
        self.registrar_cuenta_publica()
        usuario = Usuario.objects.get(username='nuevo_residente')
        persona_id = usuario.persona_id
        self.login_admin()

        response = self.client.post(f'/administrador/modulo/usuarios/{usuario.pk}/bloquear/')

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Usuario.objects.filter(pk=usuario.pk).exists())
        self.assertTrue(Persona.objects.filter(pk=persona_id).exists())

    def test_usuario_no_administrador_no_puede_validar_cuentas(self):
        residente = Usuario.objects.create(
            username='residente_prueba',
            password=set_schema_password('ClaveSegura123!'),
            estado_usuario=self.estado,
            persona=self.persona,
            rol=self.rol_residente,
        )
        self.client.post('/', {
            'username': residente.username,
            'password': 'ClaveSegura123!',
        })

        response = self.client.post('/administrador/modulo/usuarios/999/validar/')
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response['Location'].startswith('/residente/'))

    def test_perfil_esta_disponible_para_los_tres_roles(self):
        residente = Usuario.objects.create(
            username='perfil_residente',
            password=set_schema_password('ClaveSegura123!'),
            estado_usuario=self.estado,
            persona=Persona.objects.create(
                tipo_documento=self.tipo_doc,
                numero_documento='900000003',
                nombres='Rosa',
                apellidos='Residente',
            ),
            rol=self.rol_residente,
        )
        vigilante = Usuario.objects.create(
            username='perfil_vigilante',
            password=set_schema_password('ClaveSegura123!'),
            estado_usuario=self.estado,
            persona=Persona.objects.create(
                tipo_documento=self.tipo_doc,
                numero_documento='900000004',
                nombres='Víctor',
                apellidos='Vigilante',
            ),
            rol=self.rol_vigilante,
        )

        for usuario in (self.admin, residente, vigilante):
            with self.subTest(rol=usuario.rol.nombre):
                self.login_as(usuario)
                response = self.client.get('/perfil/')

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, usuario.username)
                self.assertContains(response, 'href="/perfil/"')
                self.assertNotContains(response, 'name="username"')

    def test_perfil_exige_contrasena_actual_y_permite_editar_datos_y_contrasena(self):
        self.login_admin()
        persona = self.admin.persona
        datos = {
            'tipo_documento': self.tipo_doc.pk,
            'numero_documento': persona.numero_documento,
            'nombres': 'Nombre actualizado',
            'apellidos': 'Apellido actualizado',
            'telefono': '3001234567',
            'correo': 'actualizado@example.com',
            'new_password': 'PerfilNueva456!',
            'confirm_new_password': 'PerfilNueva456!',
        }

        response = self.client.post('/perfil/', {
            **datos,
            'current_password': 'ContrasenaIncorrecta123!',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'La contraseña actual no es correcta.')
        persona.refresh_from_db()
        self.admin.refresh_from_db()
        self.assertEqual(persona.nombres, 'Admin')
        self.assertTrue(check_schema_password('ClaveSegura123!', self.admin.password))

        response = self.client.post('/perfil/', {
            **datos,
            'current_password': 'ClaveSegura123!',
            'username': 'nombre_no_permitido',
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/perfil/')
        persona.refresh_from_db()
        self.admin.refresh_from_db()
        self.assertEqual(persona.nombres, 'Nombre actualizado')
        self.assertEqual(persona.apellidos, 'Apellido actualizado')
        self.assertEqual(persona.correo, 'actualizado@example.com')
        self.assertEqual(self.admin.username, 'admin_usuarios_test')
        self.assertTrue(check_schema_password('PerfilNueva456!', self.admin.password))
        self.assertFalse(check_schema_password('ClaveSegura123!', self.admin.password))
