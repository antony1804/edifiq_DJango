from apps.core.pruebas.base import BasePruebasResidenciales
from datetime import date, timedelta
from django.utils import timezone
from apps.residentes.models import Apartamento
from apps.reservas.models import Reserva, ZonaComun


class ReservasTests(BasePruebasResidenciales):
    def test_residente_solicita_reserva_en_modal_y_puede_editarla(self):

        self.login_schema_user(self.tenant_user)

        listado = self.client.get('/residente/modulo/reservas/')

        self.assertEqual(listado.status_code, 200)

        self.assertContains(listado, 'js-open-reserva-form')

        self.assertContains(listado, 'Estado de reserva')



        formulario = self.client.get('/residente/modulo/reservas/nuevo/?modal=1')

        self.assertEqual(formulario.status_code, 200)

        self.assertContains(formulario, 'name="zona"')

        self.assertContains(formulario, 'name="fecha_reserva"')

        self.assertNotContains(formulario, 'name="estado_reserva"')

        self.assertNotContains(formulario, 'name="apartamento"')



        fecha_reserva = (date.today() + timedelta(days=3)).isoformat()

        response = self.client.post(

            '/residente/modulo/reservas/nuevo/?modal=1',

            {

                'modal': '1',

                'zona': str(self.zona_comun.pk),

                'fecha_reserva': fecha_reserva,

                'hora_inicio': '12:00',

                'hora_fin': '13:00',

                'cantidad_invitados': '4',

            },

        )

        self.assertEqual(response.status_code, 302)

        reserva = Reserva.objects.get(apartamento=self.a1)

        self.assertEqual(reserva.estado_reserva, self.estado_reserva_pendiente)

        self.assertEqual(reserva.cantidad_invitados, 4)



        key = str(reserva.pk)

        edit_form = self.client.get(f'/residente/modulo/reservas/{key}/editar/?modal=1')

        self.assertEqual(edit_form.status_code, 200)

        response = self.client.post(

            f'/residente/modulo/reservas/{key}/editar/?modal=1',

            {

                'modal': '1',

                'zona': str(self.zona_comun.pk),

                'fecha_reserva': fecha_reserva,

                'hora_inicio': '13:00',

                'hora_fin': '14:00',

                'cantidad_invitados': '5',

            },

        )

        self.assertEqual(response.status_code, 302)

        reserva.refresh_from_db()

        self.assertEqual(reserva.estado_reserva, self.estado_reserva_pendiente)

        self.assertEqual(reserva.hora_inicio.strftime('%H:%M'), '13:00')

        self.assertEqual(reserva.cantidad_invitados, 5)

    def test_residente_con_varios_apartamentos_puede_elegir_apartamento_para_reserva(self):

        self.login_schema_user(self.owner_user)

        formulario = self.client.get('/residente/modulo/reservas/nuevo/?modal=1')

        self.assertEqual(formulario.status_code, 200)

        self.assertContains(formulario, 'name="apartamento"')



        response = self.client.post(

            '/residente/modulo/reservas/nuevo/?modal=1',

            {

                'modal': '1',

                'zona': str(self.zona_comun.pk),

                'apartamento': str(self.a2.pk),

                'fecha_reserva': (date.today() + timedelta(days=8)).isoformat(),

                'hora_inicio': '12:00',

                'hora_fin': '13:00',

                'cantidad_invitados': '2',

            },

        )



        self.assertEqual(response.status_code, 302)

        reserva = Reserva.objects.get()

        self.assertEqual(reserva.apartamento, self.a2)

        self.assertEqual(reserva.estado_reserva, self.estado_reserva_pendiente)

    def test_reserva_rechaza_horas_de_inicio_y_fin_iguales(self):

        self.login_schema_user(self.tenant_user)

        response = self.client.post(

            '/residente/modulo/reservas/nuevo/?modal=1',

            {

                'modal': '1',

                'zona': str(self.zona_comun.pk),

                'fecha_reserva': (date.today() + timedelta(days=9)).isoformat(),

                'hora_inicio': '13:00',

                'hora_fin': '13:00',

                'cantidad_invitados': '2',

            },

        )



        self.assertEqual(response.status_code, 400)

        self.assertContains(response, 'no pueden ser iguales', status_code=400)

        self.assertFalse(Reserva.objects.exists())

    def test_reserva_permite_horario_que_cruza_medianoche(self):

        self.login_schema_user(self.tenant_user)

        fecha_reserva = date.today() + timedelta(days=9)



        response = self.client.post(

            '/residente/modulo/reservas/nuevo/?modal=1',

            {

                'modal': '1',

                'zona': str(self.zona_comun.pk),

                'fecha_reserva': fecha_reserva.isoformat(),

                'hora_inicio': '19:30',

                'hora_fin': '03:00',

                'cantidad_invitados': '2',

            },

        )



        self.assertEqual(response.status_code, 302)

        reserva = Reserva.objects.get()

        self.assertEqual(reserva.hora_inicio.strftime('%H:%M'), '19:30')

        self.assertEqual(reserva.hora_fin.strftime('%H:%M'), '03:00')

    def test_reserva_detecta_solapamiento_entre_dias_consecutivos(self):

        fecha_reserva = date.today() + timedelta(days=10)

        Reserva.objects.create(

            fecha_reserva=fecha_reserva,

            hora_inicio='23:00',

            hora_fin='03:00',

            cantidad_invitados=2,

            estado_reserva=self.estado_reserva_aprobada,

            zona=self.zona_comun,

            apartamento=self.a2,

        )

        self.login_schema_user(self.tenant_user)



        response = self.client.post(

            '/residente/modulo/reservas/nuevo/?modal=1',

            {

                'modal': '1',

                'zona': str(self.zona_comun.pk),

                'fecha_reserva': (fecha_reserva + timedelta(days=1)).isoformat(),

                'hora_inicio': '02:00',

                'hora_fin': '04:00',

                'cantidad_invitados': '2',

            },

        )



        self.assertEqual(response.status_code, 400)

        self.assertContains(response, 'reserva aprobada', status_code=400)

    def test_reserva_detecta_conflicto_que_comienza_al_dia_siguiente(self):

        fecha_reserva = date.today() + timedelta(days=11)

        Reserva.objects.create(

            fecha_reserva=fecha_reserva + timedelta(days=1),

            hora_inicio='01:00',

            hora_fin='03:00',

            cantidad_invitados=2,

            estado_reserva=self.estado_reserva_aprobada,

            zona=self.zona_comun,

            apartamento=self.a2,

        )

        self.login_schema_user(self.tenant_user)



        response = self.client.post(

            '/residente/modulo/reservas/nuevo/?modal=1',

            {

                'modal': '1',

                'zona': str(self.zona_comun.pk),

                'fecha_reserva': fecha_reserva.isoformat(),

                'hora_inicio': '22:00',

                'hora_fin': '02:00',

                'cantidad_invitados': '2',

            },

        )



        self.assertEqual(response.status_code, 400)

        self.assertContains(response, 'reserva aprobada', status_code=400)

    def test_reservas_rechazan_fechas_pasadas_para_admin_y_residente(self):

        fecha_pasada = (timezone.localdate() - timedelta(days=1)).isoformat()

        for usuario, ruta, apartamento in (

            (self.admin_user, '/administrador', self.a1),

            (self.tenant_user, '/residente', None),

        ):

            self.login_schema_user(usuario)

            datos = {

                'modal': '1',

                'zona': str(self.zona_comun.pk),

                'fecha_reserva': fecha_pasada,

                'hora_inicio': '10:00',

                'hora_fin': '11:00',

                'cantidad_invitados': '2',

            }

            if apartamento:

                datos['apartamento'] = str(apartamento.pk)

                datos['estado_reserva'] = str(self.estado_reserva_pendiente.pk)



            response = self.client.post(

                f'{ruta}/modulo/reservas/nuevo/?modal=1',

                datos,

            )



            self.assertEqual(response.status_code, 400)

            self.assertContains(response, 'fecha no puede ser anterior a hoy', status_code=400)

        self.assertFalse(Reserva.objects.exists())

    def test_formulario_admin_solo_muestra_apartamentos_con_residentes_asignados(self):

        apartamento_vacio = Apartamento.objects.create(

            torre=self.a1.torre,

            numero_apartamento='103',

            piso=1,

        )

        self.login_schema_user(self.admin_user)



        response = self.client.get('/administrador/modulo/reservas/nuevo/?modal=1')



        self.assertEqual(response.status_code, 200)

        apartamento_ids = set(

            response.context['form'].fields['apartamento'].queryset.values_list('pk', flat=True)

        )

        self.assertEqual(apartamento_ids, {self.a1.pk, self.a2.pk})

        self.assertNotIn(apartamento_vacio.pk, apartamento_ids)

    def test_administrador_aprueba_y_residente_cancela_reserva_aprobada(self):

        self.login_schema_user(self.admin_user)

        response = self.client.get('/administrador/modulo/reservas/nuevo/?modal=1')

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, 'name="apartamento"')

        self.assertContains(response, 'name="estado_reserva"')



        response = self.client.post(

            '/administrador/modulo/reservas/nuevo/?modal=1',

            {

                'modal': '1',

                'zona': str(self.zona_comun.pk),

                'apartamento': str(self.a1.pk),

                'fecha_reserva': (date.today() + timedelta(days=4)).isoformat(),

                'hora_inicio': '10:00',

                'hora_fin': '11:00',

                'cantidad_invitados': '3',

                'estado_reserva': str(self.estado_reserva_pendiente.pk),

            },

        )

        self.assertEqual(response.status_code, 302)

        reserva = Reserva.objects.get(apartamento=self.a1)



        response = self.client.post(

            f'/administrador/modulo/reservas/{reserva.pk}/aprobar-reserva/'

        )

        self.assertEqual(response.status_code, 302)

        reserva.refresh_from_db()

        self.assertEqual(reserva.estado_reserva, self.estado_reserva_aprobada)



        self.login_schema_user(self.tenant_user)

        response = self.client.post(

            f'/residente/modulo/reservas/{reserva.pk}/cancelar-reserva/'

        )

        self.assertEqual(response.status_code, 302)

        reserva.refresh_from_db()

        self.assertEqual(reserva.estado_reserva, self.estado_reserva_cancelada)

    def test_reserva_solo_bloquea_solapamientos_con_reservas_aprobadas(self):

        fecha_reserva = date.today() + timedelta(days=5)

        Reserva.objects.create(

            fecha_reserva=fecha_reserva,

            hora_inicio='10:00',

            hora_fin='11:00',

            cantidad_invitados=2,

            estado_reserva=self.estado_reserva_pendiente,

            zona=self.zona_comun,

            apartamento=self.a2,

        )

        self.login_schema_user(self.tenant_user)

        response = self.client.post(

            '/residente/modulo/reservas/nuevo/?modal=1',

            {

                'modal': '1',

                'zona': str(self.zona_comun.pk),

                'fecha_reserva': fecha_reserva.isoformat(),

                'hora_inicio': '10:30',

                'hora_fin': '11:30',

                'cantidad_invitados': '2',

            },

        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(Reserva.objects.filter(fecha_reserva=fecha_reserva).count(), 2)



        Reserva.objects.create(

            fecha_reserva=fecha_reserva,

            hora_inicio='10:00',

            hora_fin='11:00',

            cantidad_invitados=2,

            estado_reserva=self.estado_reserva_aprobada,

            zona=self.zona_comun,

            apartamento=self.a2,

        )

        response = self.client.post(

            '/residente/modulo/reservas/nuevo/?modal=1',

            {

                'modal': '1',

                'zona': str(self.zona_comun.pk),

                'fecha_reserva': fecha_reserva.isoformat(),

                'hora_inicio': '10:30',

                'hora_fin': '11:30',

                'cantidad_invitados': '2',

            },

        )

        self.assertEqual(response.status_code, 400)

        self.assertContains(response, 'reserva aprobada', status_code=400)

        self.assertEqual(Reserva.objects.filter(fecha_reserva=fecha_reserva).count(), 3)

    def test_administrador_no_puede_aprobar_un_solapamiento(self):

        fecha_reserva = date.today() + timedelta(days=7)

        aprobada = Reserva.objects.create(

            fecha_reserva=fecha_reserva,

            hora_inicio='09:00',

            hora_fin='10:00',

            cantidad_invitados=2,

            estado_reserva=self.estado_reserva_aprobada,

            zona=self.zona_comun,

            apartamento=self.a1,

        )

        pendiente = Reserva.objects.create(

            fecha_reserva=fecha_reserva,

            hora_inicio='09:30',

            hora_fin='10:30',

            cantidad_invitados=2,

            estado_reserva=self.estado_reserva_pendiente,

            zona=self.zona_comun,

            apartamento=self.a2,

        )

        self.login_schema_user(self.admin_user)



        response = self.client.post(

            f'/administrador/modulo/reservas/{pendiente.pk}/aprobar-reserva/',

            follow=True,

        )



        self.assertEqual(response.status_code, 200)

        self.assertContains(

            response,

            'No puedes aprobar esta reserva porque ya hay una reserva aprobada en ese horario.',

        )

        self.assertContains(response, 'class="notice notice-error"')

        aprobada.refresh_from_db()

        pendiente.refresh_from_db()

        self.assertEqual(aprobada.estado_reserva, self.estado_reserva_aprobada)

        self.assertEqual(pendiente.estado_reserva, self.estado_reserva_pendiente)

    def test_filtros_de_reservas_por_zona_estado_fecha_y_minimo_de_invitados(self):

        Reserva.objects.create(

            fecha_reserva=date.today() + timedelta(days=6),

            hora_inicio='15:00',

            hora_fin='16:00',

            cantidad_invitados=8,

            estado_reserva=self.estado_reserva_aprobada,

            zona=self.zona_comun,

            apartamento=self.a1,

        )

        self.login_schema_user(self.admin_user)

        response = self.client.get(

            '/administrador/modulo/reservas/',

            {

                'reserva_zona': str(self.zona_comun.pk),

                'reserva_estado': 'Aprobada',

                'reserva_desde': (date.today() + timedelta(days=6)).isoformat(),

                'reserva_hasta': (date.today() + timedelta(days=6)).isoformat(),

                'invitados_minimos': '8',

            },

        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(len(response.context['rows']), 1)

    def test_administrador_registra_zona_comun_desde_modal(self):

        self.login_schema_user(self.admin_user)



        listado = self.client.get('/administrador/modulo/zonas/')

        formulario = self.client.get('/administrador/modulo/zonas/nuevo/?modal=1')



        self.assertEqual(listado.status_code, 200)

        self.assertContains(listado, 'js-open-zona-form')

        self.assertContains(listado, 'zona-form-modal')

        self.assertEqual(formulario.status_code, 200)

        self.assertContains(formulario, 'name="modal" value="1"')

        self.assertContains(formulario, 'Registrar zona')



        response = self.client.post(

            '/administrador/modulo/zonas/nuevo/?modal=1',

            {'modal': '1', 'nombre': 'Salón social', 'descripcion': 'Espacio común'},

        )



        self.assertEqual(response.status_code, 302)

        self.assertTrue(ZonaComun.objects.filter(nombre='Salón social').exists())
