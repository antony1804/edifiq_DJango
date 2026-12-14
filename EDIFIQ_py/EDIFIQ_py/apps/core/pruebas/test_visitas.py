from apps.core.pruebas.base import BasePruebasResidenciales
from datetime import timedelta
from unittest.mock import patch
from django.http import HttpResponse
from django.utils import timezone
from apps.core.models import Rol, Usuario
from apps.core.seguridad.autenticacion_esquema import set_schema_password
from apps.personas.models import Persona
from apps.residentes.models import Apartamento
from apps.visitas.models import Visita


class VisitasTests(BasePruebasResidenciales):
    def test_visitas_admin_y_vigilante_solo_muestran_apartamentos_asignados(self):

        torre = self.a1.torre

        apartamento_sin_residentes = Apartamento.objects.create(

            torre=torre,

            numero_apartamento='999',

            piso=1,

        )

        persona_vigilante = Persona.objects.create(

            tipo_documento=self.tipo_doc,

            numero_documento='100000098',

            nombres='Vigilante',

            apellidos='Prueba',

        )

        vigilante = Usuario.objects.create(

            username='vigilante_visitas_test',

            password=set_schema_password('prueba-segura-123'),

            estado_usuario=self.estado_activo,

            persona=persona_vigilante,

            rol=Rol.objects.create(nombre='Vigilante'),

        )



        for usuario, prefijo in (

            (self.admin_user, '/administrador'),

            (vigilante, '/vigilante'),

        ):

            self.login_schema_user(usuario)

            response = self.client.get(f'{prefijo}/modulo/visitas/nuevo/?modal=1')

            self.assertEqual(response.status_code, 200)

            apartamentos = response.context['form'].fields['apartamento'].queryset

            self.assertEqual(

                set(apartamentos.values_list('pk', flat=True)),

                {self.a1.pk, self.a2.pk},

            )

            self.assertNotIn(

                apartamento_sin_residentes.pk,

                apartamentos.values_list('pk', flat=True),

            )

    def test_visitas_rechazan_ingreso_pasado_para_todos_los_roles(self):

        persona_vigilante = Persona.objects.create(

            tipo_documento=self.tipo_doc,

            numero_documento='100000097',

            nombres='Vigilante',

            apellidos='Fecha',

        )

        vigilante = Usuario.objects.create(

            username='vigilante_fecha_test',

            password=set_schema_password('prueba-segura-123'),

            estado_usuario=self.estado_activo,

            persona=persona_vigilante,

            rol=Rol.objects.create(nombre='Vigilante'),

        )

        fecha_pasada = timezone.localtime(

            timezone.now() - timedelta(days=1)

        ).strftime('%Y-%m-%dT%H:%M')

        datos = {

            'modal': '1',

            'tipo_visita': str(self.tipo_visita.pk),

            'tipo_documento': str(self.tipo_doc.pk),

            'nombre_visitante': 'Visitante Prueba',

            'documento_visitante': '12345678',

            'motivo_visita': 'Prueba',

            'apartamento': str(self.a1.pk),

            'fecha_ingreso': fecha_pasada,

            'fecha_salida': '',

        }



        for usuario, prefijo in (

            (self.admin_user, '/administrador'),

            (vigilante, '/vigilante'),

            (self.tenant_user, '/residente'),

        ):

            self.login_schema_user(usuario)

            response = self.client.post(

                f'{prefijo}/modulo/visitas/nuevo/?modal=1',

                datos,

            )

            self.assertEqual(response.status_code, 400)

            self.assertIn('fecha_ingreso', response.context['form'].errors)

    def test_visitas_admin_y_vigilante_rechazan_salida_anterior_al_ingreso(self):

        persona_vigilante = Persona.objects.create(

            tipo_documento=self.tipo_doc,

            numero_documento='100000096',

            nombres='Vigilante',

            apellidos='Salida',

        )

        vigilante = Usuario.objects.create(

            username='vigilante_salida_test',

            password=set_schema_password('prueba-segura-123'),

            estado_usuario=self.estado_activo,

            persona=persona_vigilante,

            rol=Rol.objects.create(nombre='Vigilante'),

        )

        fecha_ingreso = timezone.localtime(

            timezone.now() + timedelta(days=1)

        ).strftime('%Y-%m-%dT%H:%M')

        fecha_salida = timezone.localtime(

            timezone.now()

        ).strftime('%Y-%m-%dT%H:%M')

        datos = {

            'modal': '1',

            'tipo_visita': str(self.tipo_visita.pk),

            'tipo_documento': str(self.tipo_doc.pk),

            'nombre_visitante': 'Visitante Prueba',

            'documento_visitante': '12345678',

            'motivo_visita': 'Prueba',

            'apartamento': str(self.a1.pk),

            'fecha_ingreso': fecha_ingreso,

            'fecha_salida': fecha_salida,

        }



        for usuario, prefijo in (

            (self.admin_user, '/administrador'),

            (vigilante, '/vigilante'),

        ):

            self.login_schema_user(usuario)

            response = self.client.post(

                f'{prefijo}/modulo/visitas/nuevo/?modal=1',

                datos,

            )

            self.assertEqual(response.status_code, 400)

            self.assertIn('fecha_salida', response.context['form'].errors)

    def test_administrador_puede_abrir_formulario_nueva_visita(self):

        self.login_schema_user(self.admin_user)



        response = self.client.get('/administrador/modulo/visitas/nuevo/?modal=1')



        self.assertEqual(response.status_code, 200)

        self.assertContains(response, 'Registrar visita')

    def test_residente_abre_formulario_de_visita_en_modal(self):

        self.login_schema_user(self.tenant_user)



        listado = self.client.get('/residente/modulo/visitas/')

        formulario = self.client.get('/residente/modulo/visitas/nuevo/?modal=1')



        self.assertEqual(listado.status_code, 200)

        self.assertContains(listado, 'visita-form-modal')

        self.assertContains(listado, 'js-open-visita-form')

        self.assertEqual(formulario.status_code, 200)

        self.assertContains(formulario, 'name="modal" value="1"')

        self.assertContains(formulario, 'Registrar visita')

    def test_visita_creada_por_administrador_espera_autorizacion(self):

        self.login_schema_user(self.admin_user)

        fecha_futura = timezone.localtime(

            timezone.now() + timedelta(days=1)

        ).strftime('%Y-%m-%dT%H:%M')



        response = self.client.post(

            '/administrador/modulo/visitas/nuevo/?modal=1',

            {

                'modal': '1',

                'tipo_visita': str(self.tipo_visita.pk),

                'tipo_documento': str(self.tipo_doc.pk),

                'nombre_visitante': 'Visita Admin',

                'documento_visitante': '12345678',

                'motivo_visita': 'Prueba',

                'apartamento': str(self.a1.pk),

                'fecha_ingreso': fecha_futura,

                'fecha_salida': '',

            },

        )



        self.assertEqual(response.status_code, 302)

        visita = Visita.objects.get(nombre_visitante='Visita Admin')

        self.assertEqual(visita.estado_visita.nombre, 'Pendiente')

        self.assertFalse(visita.autorizada)

        self.assertIsNone(visita.fecha_salida)

    def test_visita_creada_por_residente_queda_autorizada(self):

        self.login_schema_user(self.tenant_user)

        fecha_futura = timezone.localtime(

            timezone.now() + timedelta(days=1)

        ).strftime('%Y-%m-%dT%H:%M')



        response = self.client.post(

            '/residente/modulo/visitas/nuevo/?modal=1',

            {

                'modal': '1',

                'tipo_visita': str(self.tipo_visita.pk),

                'tipo_documento': str(self.tipo_doc.pk),

                'nombre_visitante': 'Visita Residente',

                'documento_visitante': '12345678',

                'motivo_visita': 'Prueba',

                'apartamento': str(self.a1.pk),

                'fecha_ingreso': fecha_futura,

                'fecha_salida': '',

            },

        )



        self.assertEqual(response.status_code, 302)

        visita = Visita.objects.get(nombre_visitante='Visita Residente')

        self.assertEqual(visita.estado_visita.nombre, 'Pendiente')

        self.assertTrue(visita.autorizada)

    def test_administrador_vigilante_y_residente_pueden_cancelar_visita(self):

        vigilante_role = Rol.objects.create(nombre='Vigilante')

        vigilante_persona = Persona.objects.create(

            tipo_documento=self.tipo_doc,

            numero_documento='100000098',

            nombres='Vigilante',

            apellidos='Prueba',

        )

        vigilante = Usuario.objects.create(

            username='vigilante_cancel_test',

            password=set_schema_password('prueba-segura-123'),

            estado_usuario=self.estado_activo,

            persona=vigilante_persona,

            rol=vigilante_role,

        )

        for usuario, namespace in (

            (self.admin_user, 'administrador'),

            (vigilante, 'vigilante'),

            (self.tenant_user, 'residente'),

        ):

            visita = self.crear_visita()

            self.login_schema_user(usuario)

            response = self.client.post(

                f'/{namespace}/modulo/visitas/{visita.pk}/cancelar-visita/'

            )



            self.assertEqual(response.status_code, 302)

            visita.refresh_from_db()

            self.assertEqual(visita.estado_visita, self.estado_visita_cancelada)

            self.assertIsNone(visita.fecha_salida)

    def test_residente_no_puede_cancelar_visita_de_otro_apartamento(self):

        visita = self.crear_visita()

        visita.apartamento = self.a2

        visita.save(update_fields=['apartamento'])

        self.login_schema_user(self.tenant_user)



        response = self.client.post(

            f'/residente/modulo/visitas/{visita.pk}/cancelar-visita/'

        )



        self.assertEqual(response.status_code, 403)

        visita.refresh_from_db()

        self.assertEqual(visita.estado_visita, self.estado_visita_pendiente)

    def test_residente_autoriza_y_vigilante_finaliza_visita(self):

        visita = self.crear_visita()

        self.login_schema_user(self.tenant_user)



        response = self.client.post(

            f'/residente/modulo/visitas/{visita.pk}/autorizar-visita/'

        )



        self.assertEqual(response.status_code, 302)

        visita.refresh_from_db()

        self.assertTrue(visita.autorizada)

        self.assertEqual(visita.estado_visita.nombre, 'Pendiente')



        response = self.client.post(

            f'/residente/modulo/visitas/{visita.pk}/finalizar-visita/'

        )

        self.assertEqual(response.status_code, 403)

        visita.refresh_from_db()

        self.assertIsNone(visita.fecha_salida)



        vigilante_role = Rol.objects.create(nombre='Vigilante')

        vigilante_persona = Persona.objects.create(

            tipo_documento=self.tipo_doc,

            numero_documento='100000098',

            nombres='Vigilante',

            apellidos='Prueba',

        )

        vigilante = Usuario.objects.create(

            username='vigilante_test',

            password=set_schema_password('prueba-segura-123'),

            estado_usuario=self.estado_activo,

            persona=vigilante_persona,

            rol=vigilante_role,

        )

        self.login_schema_user(vigilante)

        response = self.client.post(

            f'/vigilante/modulo/visitas/{visita.pk}/finalizar-visita/'

        )



        self.assertEqual(response.status_code, 302)

        visita.refresh_from_db()

        self.assertEqual(visita.estado_visita.nombre, 'Finalizada')

        self.assertIsNotNone(visita.fecha_salida)

    def test_filtros_de_visitas_y_reporte_pdf(self):

        self.crear_visita()

        self.login_schema_user(self.admin_user)

        fecha_desde = '2000-01-01'

        filtros = {

            'visita_tipo': str(self.tipo_visita.pk),

            'visita_estado': 'pendiente',

            'visita_torre': str(self.a1.torre_id),

            'ingreso_desde': fecha_desde,

        }

        for key, value in filtros.items():

            response = self.client.get('/administrador/modulo/visitas/', {key: value})

            self.assertEqual(

                len(response.context['rows']),

                1,

                f'El filtro {key} no devolvió la visita esperada.',

            )



        response = self.client.get('/administrador/modulo/visitas/', filtros)



        self.assertEqual(response.status_code, 200)

        self.assertEqual(len(response.context['rows']), 1)



        filtros['salida_desde'] = fecha_desde

        response = self.client.get('/administrador/modulo/visitas/', filtros)

        self.assertEqual(len(response.context['rows']), 0)



        filtros.pop('salida_desde')

        response = self.client.get('/administrador/modulo/visitas/reporte.pdf', filtros)

        self.assertEqual(response.status_code, 200)

        self.assertEqual(response['Content-Type'], 'application/pdf')

        self.assertTrue(response.content.startswith(b'%PDF'))

    @patch('apps.core.vistas.reportes.generar_reporte_pdf')
    def test_reporte_pdf_recibe_el_usuario_que_lo_genero(self, generar_pdf):
        self.login_schema_user(self.admin_user)
        generar_pdf.return_value = HttpResponse(
            b'%PDF-test',
            content_type='application/pdf',
        )

        response = self.client.get('/administrador/modulo/personas/reporte.pdf')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            generar_pdf.call_args.kwargs['generated_by'],
            self.admin_user.username,
        )
        self.assertTrue(generar_pdf.call_args.kwargs['generated_by_role'])
