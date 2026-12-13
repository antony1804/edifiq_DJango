from apps.core.pruebas.base import BasePruebasResidenciales
from apps.residentes.models import Apartamento, ApartamentoPersona, Torre


class ApartamentosTests(BasePruebasResidenciales):
    def test_crear_torre_individual_rechaza_nombre_duplicado(self):

        self.login_schema_user(self.admin_user)



        response = self.client.post(

            '/administrador/modulo/torres/nuevo/',

            {'nombre_torre': ' torre PRUEBAS '},

        )



        self.assertEqual(response.status_code, 200)

        self.assertIn('Ya existe una torre con ese nombre.', response.context['form'].errors['nombre_torre'])

        self.assertEqual(Torre.objects.filter(nombre_torre__iexact='Torre pruebas').count(), 1)

    def test_torre_masiva_rechaza_duplicados_y_limita_pisos_a_setenta(self):

        self.login_schema_user(self.admin_user)

        url = '/administrador/torres/generacion-masiva/?modal=1'

        base_data = {

            'modal': '1',

            'nombre_torre': 'Torre pruebas',

            'pisos': '1',

            'apartamentos_por_piso': '1',

            'primer_piso': '1',

        }



        duplicate = self.client.post(url, base_data)

        self.assertEqual(duplicate.status_code, 400)

        self.assertIn('nombre_torre', duplicate.context['form'].errors)



        too_many_floors = self.client.post(url, {

            **base_data,

            'nombre_torre': 'Torre nueva',

            'pisos': '71',

        })

        self.assertEqual(too_many_floors.status_code, 400)

        self.assertIn('pisos', too_many_floors.context['form'].errors)

        self.assertFalse(Torre.objects.filter(nombre_torre='Torre nueva').exists())



        maximum = self.client.post(url, {

            **base_data,

            'nombre_torre': 'Torre setenta',

            'pisos': '70',

        })

        self.assertEqual(maximum.status_code, 302)

        self.assertEqual(

            Apartamento.objects.filter(torre__nombre_torre='Torre setenta').count(),

            70,

        )

    def test_apartamento_rechaza_numero_duplicado_y_piso_sobre_el_maximo_de_torre(self):

        self.login_schema_user(self.admin_user)

        url = '/administrador/modulo/apartamentos/nuevo/?modal=1'

        base_data = {

            'modal': '1',

            'torre': str(self.a1.torre_id),

            'numero_apartamento': '101',

            'piso': '1',

            'activo': 'on',

        }



        duplicate = self.client.post(url, base_data)

        self.assertEqual(duplicate.status_code, 400)

        self.assertIn('numero_apartamento', duplicate.context['form'].errors)



        above_existing_floors = self.client.post(url, {

            **base_data,

            'numero_apartamento': '103',

            'piso': '2',

        })

        self.assertEqual(above_existing_floors.status_code, 400)

        self.assertIn('piso', above_existing_floors.context['form'].errors)



        Apartamento.objects.create(

            torre=self.a1.torre,

            numero_apartamento='201',

            piso=2,

        )

        above_updated_maximum = self.client.post(url, {

            **base_data,

            'numero_apartamento': '301',

            'piso': '3',

        })

        self.assertEqual(above_updated_maximum.status_code, 400)

        self.assertIn('piso', above_updated_maximum.context['form'].errors)



        within_maximum = self.client.post(url, {

            **base_data,

            'numero_apartamento': '202',

            'piso': '2',

        })

        self.assertEqual(within_maximum.status_code, 302)

    def test_eliminar_torre_elimina_tambien_sus_apartamentos(self):
        self.login_schema_user(self.admin_user)
        torre = Torre.objects.create(nombre_torre='Torre para eliminar')
        apartamento_uno = Apartamento.objects.create(
            torre=torre,
            numero_apartamento='101',
            piso=1,
        )
        apartamento_dos = Apartamento.objects.create(
            torre=torre,
            numero_apartamento='201',
            piso=2,
        )

        response = self.client.post(
            f'/administrador/modulo/torres/{torre.pk}/eliminar/',
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Torre.objects.filter(pk=torre.pk).exists())
        self.assertFalse(Apartamento.objects.filter(
            pk__in=(apartamento_uno.pk, apartamento_dos.pk),
        ).exists())

    def test_no_eliminar_torre_si_un_apartamento_tiene_registros_protegidos(self):
        self.login_schema_user(self.admin_user)
        torre = Torre.objects.create(nombre_torre='Torre protegida')
        apartamento = Apartamento.objects.create(
            torre=torre,
            numero_apartamento='101',
            piso=1,
        )
        apartamento_sin_vinculos = Apartamento.objects.create(
            torre=torre,
            numero_apartamento='102',
            piso=1,
        )

        ApartamentoPersona.objects.create(
            persona=self.propietario,
            apartamento=apartamento,
            tipo_residente=self.tipo_prop,
            fecha_ingreso=self.propietario.fecha_creacion.date(),
        )

        response = self.client.post(
            f'/administrador/modulo/torres/{torre.pk}/eliminar/',
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Torre.objects.filter(pk=torre.pk).exists())
        self.assertTrue(Apartamento.objects.filter(
            pk__in=(apartamento.pk, apartamento_sin_vinculos.pk),
        ).count() == 2)
        self.assertTrue(ApartamentoPersona.objects.filter(
            persona=self.propietario,
            apartamento=apartamento,
        ).exists())
