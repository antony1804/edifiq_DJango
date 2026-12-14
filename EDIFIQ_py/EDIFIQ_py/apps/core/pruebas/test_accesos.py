from apps.core.pruebas.base import BasePruebasResidenciales
from datetime import date, timedelta
from unittest.mock import patch
from apps.core.models import EstadoUsuario, Rol, Usuario
from apps.core.seguridad.autenticacion_esquema import set_schema_password
from apps.personas.models import Persona
from apps.residentes.models import ApartamentoPersona
from apps.reservas.models import Reserva


class AccesosTests(BasePruebasResidenciales):
    def test_administrador_puede_validar_todas_las_cuentas_pendientes(self):
        estado_pendiente = EstadoUsuario.objects.create(nombre='Pendiente de validación')
        usuarios_pendientes = []
        for suffix in ('uno', 'dos'):
            persona = Persona.objects.create(
                tipo_documento=self.tipo_doc,
                numero_documento=f'20000000{suffix[-1]}',
                nombres=f'Pendiente {suffix}',
                apellidos='Prueba',
            )
            usuarios_pendientes.append(
                Usuario.objects.create(
                    username=f'pendiente_{suffix}',
                    password=set_schema_password('prueba-segura-123'),
                    estado_usuario=estado_pendiente,
                    persona=persona,
                    rol=self.rol_residente,
                )
            )
        self.login_schema_user(self.admin_user)

        with patch('apps.core.vistas.usuarios.schedule_user_validated_email') as schedule_email:
            response = self.client.post('/administrador/modulo/usuarios/validar-todos/')

        self.assertRedirects(
            response,
            '/administrador/modulo/usuarios/',
            fetch_redirect_response=False,
        )
        for usuario in usuarios_pendientes:
            usuario.refresh_from_db()
            self.assertEqual(usuario.estado_usuario_id, self.estado_activo.pk)
        self.assertEqual(schedule_email.call_count, len(usuarios_pendientes))
        self.assertContains(self.client.get('/administrador/modulo/usuarios/?vista=validar'), 'Validar todos')

    def test_usuario_no_administrador_no_puede_validar_todos(self):
        self.login_schema_user(self.tenant_user)

        response = self.client.post('/administrador/modulo/usuarios/validar-todos/')

        self.assertRedirects(
            response,
            '/residente/',
            fetch_redirect_response=False,
        )

    def test_inicio_muestra_landing_aunque_haya_una_sesion_activa(self):
        self.login_schema_user(self.admin_user)

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'landing.html')
        self.assertContains(response, 'Gestiona tu conjunto')

    def test_administrador_no_tiene_modulo_residentes_pero_conserva_asignaciones(self):

        self.login_schema_user(self.admin_user)



        dashboard = self.client.get('/administrador/')

        self.assertEqual(dashboard.status_code, 200)

        visible_modules = [slug for slug, _label in dashboard.context['navigation']]

        self.assertNotIn('residentes', visible_modules)

        self.assertIn('residentes_apartamentos', visible_modules)



        self.assertEqual(

            self.client.get('/administrador/modulo/residentes/').status_code,

            403,

        )

        self.assertEqual(

            self.client.get('/administrador/modulo/residentes_apartamentos/').status_code,

            200,

        )

    def test_usuario_no_puede_entrar_si_su_persona_esta_inactiva(self):

        self.login_schema_user(self.tenant_user)

        self.arrendatario.activo = False

        self.arrendatario.save(update_fields=['activo'])



        response = self.client.get('/residente/')

        self.assertRedirects(response, '/login/', fetch_redirect_response=False)

        self.assertNotIn('_schema_user_id', self.client.session)



        response = self.client.post('/login/', {

            'username': self.tenant_user.username,

            'password': 'prueba-segura-123',

        })

        self.assertEqual(response.status_code, 200)

        self.assertNotIn('_schema_user_id', self.client.session)

        self.assertContains(

            response,

            'La persona asociada a este usuario está inactiva.',

        )

    def test_barra_lateral_usa_iconos_disponibles_y_distintos_a_landing(self):

        self.login_schema_user(self.admin_user)



        response = self.client.get('/administrador/')



        self.assertEqual(response.status_code, 200)

        for icon in (

            'inicio',

            'personas',

            'mas',

            'edificio',

            'apartamentos',

            'visitante',

            'caja',

            'factura',

            'parque',

            'fecha',

            'usuario',

            'salida',

        ):

            self.assertContains(response, f'icons/{icon}.png')

        for icon in ('comunidad', 'paquete', 'reserva', 'visita', 'recibo', 'seguridad'):

            self.assertNotContains(response, f'icons/{icon}.png')

    def test_vigilante_solo_consulta_personas_apartamentos_zonas_y_reservas(self):

        rol_vigilante = Rol.objects.create(nombre='Vigilante')

        persona_vigilante = Persona.objects.create(

            tipo_documento=self.tipo_doc,

            numero_documento='100000097',

            nombres='Vigilante',

            apellidos='Consulta',

        )

        vigilante = Usuario.objects.create(

            username='vigilante_consulta_test',

            password=set_schema_password('prueba-segura-123'),

            estado_usuario=self.estado_activo,

            persona=persona_vigilante,

            rol=rol_vigilante,

        )

        persona_consulta = Persona.objects.create(

            tipo_documento=self.tipo_doc,

            numero_documento='100000096',

            nombres='Persona',

            apellidos='Visible',

            telefono='3001234567',

            correo='visible@example.com',

        )

        ApartamentoPersona.objects.create(

            persona=persona_consulta,

            apartamento=self.a2,

            tipo_residente=self.tipo_fam,

            fecha_ingreso=date(2025, 1, 1),

        )

        reserva = Reserva.objects.create(

            fecha_reserva=date.today() + timedelta(days=5),

            hora_inicio='09:00',

            hora_fin='10:00',

            cantidad_invitados=4,

            estado_reserva=self.estado_reserva_pendiente,

            zona=self.zona_comun,

            apartamento=self.a1,

        )

        self.login_schema_user(vigilante)



        dashboard = self.client.get('/vigilante/')

        self.assertEqual(dashboard.status_code, 200)

        visible_modules = [slug for slug, _label in dashboard.context['navigation']]

        self.assertNotIn('residentes', visible_modules)

        self.assertNotIn('residentes_apartamentos', visible_modules)

        self.assertIn('personas', visible_modules)

        self.assertIn('apartamentos', visible_modules)



        personas = self.client.get('/vigilante/modulo/personas/')

        self.assertEqual(personas.status_code, 200)

        for heading in ('Tipo documento', 'Número documento', 'Nombres', 'Apellidos', 'Teléfono', 'Correo', 'Apartamento'):

            self.assertContains(personas, f'<th>{heading}</th>')

        self.assertContains(personas, 'visible@example.com')

        self.assertContains(personas, '3001234567')

        self.assertContains(personas, 'Torre pruebas - 102')

        self.assertNotContains(personas, '<th>Estado</th>')

        self.assertNotContains(personas, '<th>Acciones</th>')

        self.assertNotContains(personas, 'Desactivar')

        self.assertNotContains(personas, 'Registrar persona')



        apartamentos = self.client.get('/vigilante/modulo/apartamentos/')

        self.assertEqual(apartamentos.status_code, 200)

        self.assertContains(apartamentos, 'js-open-apartamento-ver')

        self.assertNotContains(apartamentos, 'Registrar apartamento')

        self.assertNotContains(apartamentos, 'Editar apartamento')

        self.assertNotContains(apartamentos, 'Eliminar este apartamento')



        zonas = self.client.get('/vigilante/modulo/zonas/')

        self.assertEqual(zonas.status_code, 200)

        self.assertNotContains(zonas, 'Registrar zona')



        reservas = self.client.get('/vigilante/modulo/reservas/')

        self.assertEqual(reservas.status_code, 200)

        for heading in ('Zona común', 'Apartamento', 'Fecha', 'Horario', 'Invitados', 'Estado'):

            self.assertContains(reservas, f'<th>{heading}</th>')

        self.assertContains(reservas, 'Salón social')

        self.assertContains(reservas, 'Torre pruebas - 101')

        self.assertNotContains(reservas, '<th>Acciones</th>')

        self.assertNotContains(reservas, 'Editar reserva')

        self.assertNotContains(reservas, 'Eliminar esta reserva')



        for slug in ('residentes', 'residentes_apartamentos'):

            self.assertEqual(

                self.client.get(f'/vigilante/modulo/{slug}/').status_code,

                403,

            )



        protected_operations = (

            ('/vigilante/modulo/personas/nuevo/', 'get'),

            (f'/vigilante/modulo/personas/{persona_consulta.pk}/editar/', 'get'),

            (f'/vigilante/modulo/personas/{persona_consulta.pk}/toggle-estado/', 'post'),

            ('/vigilante/modulo/apartamentos/nuevo/', 'get'),

            (f'/vigilante/modulo/apartamentos/{self.a1.pk}/editar/', 'get'),

            (f'/vigilante/modulo/apartamentos/{self.a1.pk}/eliminar/', 'post'),

            ('/vigilante/modulo/zonas/nuevo/', 'get'),

            (f'/vigilante/modulo/zonas/{self.zona_comun.pk}/editar/', 'get'),

            (f'/vigilante/modulo/zonas/{self.zona_comun.pk}/eliminar/', 'post'),

            ('/vigilante/modulo/reservas/nuevo/', 'get'),

            (f'/vigilante/modulo/reservas/{reserva.pk}/editar/', 'get'),

            (f'/vigilante/modulo/reservas/{reserva.pk}/eliminar/', 'post'),

            (f'/modulo/reservas/{reserva.pk}/cancelar-reserva/', 'post'),

        )

        for path, method in protected_operations:

            with self.subTest(path=path, method=method):

                response = getattr(self.client, method)(path)

                self.assertEqual(response.status_code, 403)
