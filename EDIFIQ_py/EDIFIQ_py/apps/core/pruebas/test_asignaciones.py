from apps.core.pruebas.base import BasePruebasResidenciales
from datetime import date
from apps.core.seguridad.acceso import apartamentos_autorizados
from apps.core.seguridad.autenticacion_esquema import SchemaUser
from apps.personas.models import Persona
from apps.residentes.models import Apartamento, ApartamentoPersona, Torre


class AsignacionesTests(BasePruebasResidenciales):
    def test_apartamentos_autorizados_por_vinculo_vigente(self):

        self.assertEqual(set(apartamentos_autorizados(SchemaUser(self.owner_user))), {self.a1.pk, self.a2.pk})

        self.assertEqual(apartamentos_autorizados(SchemaUser(self.tenant_user)), [self.a1.pk])

    def test_reasignar_pide_apartamento_tipo_y_fecha_y_conserva_vinculo_anterior(self):

        self.login_schema_user(self.admin_user)

        anterior = ApartamentoPersona.objects.get(

            apartamento=self.a1,

            persona=self.arrendatario,

        )

        key = f'{anterior.apartamento_id}-{anterior.persona_id}'

        base_url = f'/administrador/modulo/residentes_apartamentos/{key}'



        self.client.post(f'{base_url}/salida/')

        anterior.refresh_from_db()

        self.assertIsNotNone(anterior.fecha_salida)



        form_response = self.client.get(f'{base_url}/reasignar/?modal=1')

        self.assertEqual(form_response.status_code, 200)

        self.assertEqual(

            set(form_response.context['form'].fields),

            {'apartamento', 'tipo_residente', 'fecha_ingreso'},

        )



        fecha_ingreso = date(2026, 11, 30)

        response = self.client.post(

            f'{base_url}/reasignar/?modal=1',

            {

                'modal': '1',

                'apartamento': str(self.a2.pk),

                'tipo_residente': str(self.tipo_fam.pk),

                'fecha_ingreso': fecha_ingreso.isoformat(),

            },

        )



        self.assertEqual(response.status_code, 302)

        anterior.refresh_from_db()

        self.assertIsNotNone(anterior.fecha_salida)

        nueva = ApartamentoPersona.objects.get(

            apartamento=self.a2,

            persona=self.arrendatario,

        )

        self.assertEqual(nueva.tipo_residente, self.tipo_fam)

        self.assertEqual(nueva.fecha_ingreso, fecha_ingreso)

        self.assertIsNone(nueva.fecha_salida)

    def test_reasignar_al_mismo_apartamento_actualiza_el_vinculo_cerrado(self):

        self.login_schema_user(self.admin_user)

        relacion = ApartamentoPersona.objects.get(

            apartamento=self.a1,

            persona=self.arrendatario,

        )

        key = f'{relacion.apartamento_id}-{relacion.persona_id}'

        base_url = f'/administrador/modulo/residentes_apartamentos/{key}'

        self.client.post(f'{base_url}/salida/')



        fecha_ingreso = date(2026, 10, 1)

        response = self.client.post(

            f'{base_url}/reasignar/?modal=1',

            {

                'modal': '1',

                'apartamento': str(self.a1.pk),

                'tipo_residente': str(self.tipo_arr.pk),

                'fecha_ingreso': fecha_ingreso.isoformat(),

            },

        )



        self.assertEqual(response.status_code, 302)

        relacion.refresh_from_db()

        self.assertIsNone(relacion.fecha_salida)

        self.assertEqual(relacion.fecha_ingreso, fecha_ingreso)

        self.assertEqual(relacion.tipo_residente, self.tipo_arr)

    def test_administrador_consulta_vinculos_en_residentes_apartamentos(self):

        self.login_schema_user(self.admin_user)

        response = self.client.get(

            '/administrador/modulo/residentes_apartamentos/',

            {'persona': str(self.propietario.pk)},

        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(

            {row['item'].apartamento_id for row in response.context['rows']},

            {self.a1.pk, self.a2.pk},

        )

    def test_vinculos_de_residentes_apartamentos_filtran_por_torre_sin_duplicar(self):

        self.login_schema_user(self.admin_user)

        otra_torre = Torre.objects.create(nombre_torre='Torre externa')

        otro_apartamento = Apartamento.objects.create(

            torre=otra_torre,

            numero_apartamento='201',

            piso=2,

        )

        otra_persona = Persona.objects.create(

            tipo_documento=self.tipo_doc,

            numero_documento='100000095',

            nombres='Otro',

            apellidos='Residente',

        )

        ApartamentoPersona.objects.create(

            persona=otra_persona,

            apartamento=otro_apartamento,

            tipo_residente=self.tipo_prop,

            fecha_ingreso=date(2024, 4, 1),

        )

        response = self.client.get(

            '/administrador/modulo/residentes_apartamentos/',

            {'asignacion_torre': str(self.a1.torre_id)},

        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(

            {row['item'].apartamento_id for row in response.context['rows']},

            {self.a1.pk, self.a2.pk},

        )

    def test_residente_no_puede_editar_vinculo_de_otro_apartamento(self):

        self.login_schema_user(self.tenant_user)

        key = f'{self.a2.pk}-{self.familiar.pk}'

        response = self.client.get(

            f'/residente/modulo/residentes/{key}/editar/',

            follow=True,

        )

        self.assertEqual(response.status_code, 403)

    def test_residente_gestiona_familiares_desde_modal_y_apartamento(self):

        self.login_schema_user(self.tenant_user)

        listado = self.client.get('/residente/modulo/residentes/')

        self.assertEqual(listado.status_code, 200)

        self.assertContains(listado, 'Familiares')

        self.assertContains(listado, 'js-open-familiar-form')

        self.assertIn(('residentes', 'Familiares'), listado.context['navigation'])



        response = self.client.get('/residente/modulo/residentes/nuevo/?modal=1')

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, 'Registrar familiar')

        self.assertNotContains(response, 'name="apartamento"')



        response = self.client.post(

            '/residente/modulo/residentes/nuevo/?modal=1',

            {

                'modal': '1',

                'tipo_documento': str(self.tipo_doc.pk),

                'numero_documento': '200000001',

                'nombres': 'Familiar Nuevo',

                'apellidos': 'Prueba',

                'telefono': '3001234567',

                'correo': 'familiar@example.com',

            },

        )

        self.assertEqual(response.status_code, 302)

        persona = Persona.objects.get(numero_documento='200000001')

        vinculo = ApartamentoPersona.objects.get(apartamento=self.a1, persona=persona)

        self.assertEqual(vinculo.tipo_residente, self.tipo_fam)



        lista_familiares = self.client.get('/residente/modulo/residentes/', {'q': '200000001'})

        self.assertEqual(lista_familiares.status_code, 200)

        self.assertContains(lista_familiares, '3001234567')

        self.assertContains(lista_familiares, 'familiar@example.com')

        self.assertContains(lista_familiares, 'Editar')



        mis_apartamentos = self.client.get('/residente/modulo/apartamentos/')

        self.assertEqual(mis_apartamentos.status_code, 200)

        self.assertContains(mis_apartamentos, 'Familiar Nuevo')



        key = f'{self.a1.pk}-{persona.pk}'

        response = self.client.get(f'/residente/modulo/residentes/{key}/editar/?modal=1')

        self.assertEqual(response.status_code, 200)

        response = self.client.post(

            f'/residente/modulo/residentes/{key}/editar/?modal=1',

            {

                'modal': '1',

                'tipo_documento': str(self.tipo_doc.pk),

                'numero_documento': '200000001',

                'nombres': 'Familiar Editado',

                'apellidos': 'Prueba',

                'telefono': '3001234567',

                'correo': 'familiar@example.com',

            },

        )

        self.assertEqual(response.status_code, 302)

        persona.refresh_from_db()

        self.assertEqual(persona.nombres, 'Familiar Editado')



        response = self.client.post(

            f'/residente/modulo/residentes/{key}/eliminar/',

            follow=True,

        )

        self.assertEqual(response.status_code, 200)

        self.assertFalse(ApartamentoPersona.objects.filter(apartamento=self.a1, persona=persona).exists())

        self.assertTrue(Persona.objects.filter(pk=persona.pk).exists())

    def test_residente_con_varios_apartamentos_puede_elegir_donde_vincular_familiar(self):

        self.login_schema_user(self.owner_user)

        response = self.client.get('/residente/modulo/residentes/nuevo/?modal=1')

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, 'name="apartamento"')



        response = self.client.post(

            '/residente/modulo/residentes/nuevo/?modal=1',

            {

                'modal': '1',

                'apartamento': str(self.a2.pk),

                'tipo_documento': str(self.tipo_doc.pk),

                'numero_documento': '200000002',

                'nombres': 'Familiar Dos',

                'apellidos': 'Prueba',

                'telefono': '',

                'correo': '',

            },

        )

        self.assertEqual(response.status_code, 302)

        persona = Persona.objects.get(numero_documento='200000002')

        self.assertTrue(ApartamentoPersona.objects.filter(apartamento=self.a2, persona=persona).exists())

    def test_administrador_puede_eliminar_vinculo_con_clave_compuesta(self):

        self.login_schema_user(self.admin_user)

        key = f'{self.a2.pk}-{self.familiar.pk}'



        response = self.client.post(

            f'/administrador/modulo/residentes_apartamentos/{key}/eliminar/',

            follow=True,

        )



        self.assertEqual(response.status_code, 200)

        self.assertFalse(

            ApartamentoPersona.objects.filter(

                apartamento_id=self.a2.pk,

                persona_id=self.familiar.pk,

            ).exists()

        )
