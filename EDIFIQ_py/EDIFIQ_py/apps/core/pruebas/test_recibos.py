from datetime import date
from unittest.mock import patch
from django.conf import settings
from django.http import HttpResponse
from django.test import TestCase
from django.utils import timezone
from apps.core.models import EstadoRecibo, EstadoUsuario, Rol, TipoDocumento, TipoResidente, TipoServicio, Usuario
from apps.core.seguridad.autenticacion_esquema import set_schema_password
from apps.personas.models import Persona
from apps.recibos.models import Recibo
from apps.residentes.models import Apartamento, ApartamentoPersona, Torre


class RecibosWorkflowTests(TestCase):
    def setUp(self):
        self.estado_pendiente = EstadoRecibo.objects.create(nombre='Pendiente')
        self.estado_pagado = EstadoRecibo.objects.create(nombre='Pagado')
        self.servicio = TipoServicio.objects.create(nombre='Agua')
        self.estado_usuario = EstadoUsuario.objects.create(nombre='Activo')
        self.rol_admin = Rol.objects.create(nombre='Administrador')
        self.rol_vigilante = Rol.objects.create(nombre='Vigilante')
        self.rol_residente = Rol.objects.create(nombre='Residente')
        self.tipo_documento = TipoDocumento.objects.create(nombre='Cédula', abreviatura='CC')
        self.tipo_propietario = TipoResidente.objects.create(nombre='Propietario')
        self.torre = Torre.objects.create(nombre_torre='Torre recibos')
        self.apartamento = Apartamento.objects.create(
            torre=self.torre, numero_apartamento='201', piso=2, activo=True
        )
        self.otro_apartamento = Apartamento.objects.create(
            torre=self.torre, numero_apartamento='202', piso=2, activo=True
        )
        self.persona_residente = Persona.objects.create(
            tipo_documento=self.tipo_documento,
            numero_documento='200000001',
            nombres='Residente',
            apellidos='Prueba',
        )
        self.persona_admin = Persona.objects.create(
            tipo_documento=self.tipo_documento,
            numero_documento='200000002',
            nombres='Admin',
            apellidos='Prueba',
        )
        self.persona_vigilante = Persona.objects.create(
            tipo_documento=self.tipo_documento,
            numero_documento='200000003',
            nombres='Vigilante',
            apellidos='Prueba',
        )
        self.residente = Usuario.objects.create(
            username='recibo_residente',
            password=set_schema_password('prueba-segura-123'),
            estado_usuario=self.estado_usuario,
            persona=self.persona_residente,
            rol=self.rol_residente,
        )
        self.admin = Usuario.objects.create(
            username='recibo_admin',
            password=set_schema_password('prueba-segura-123'),
            estado_usuario=self.estado_usuario,
            persona=self.persona_admin,
            rol=self.rol_admin,
        )
        self.vigilante = Usuario.objects.create(
            username='recibo_vigilante',
            password=set_schema_password('prueba-segura-123'),
            estado_usuario=self.estado_usuario,
            persona=self.persona_vigilante,
            rol=self.rol_vigilante,
        )
        ApartamentoPersona.objects.create(
            persona=self.persona_residente,
            apartamento=self.apartamento,
            tipo_residente=self.tipo_propietario,
            fecha_ingreso=date(2024, 1, 1),
        )

    def login_schema_user(self, usuario):
        session = self.client.session
        session['_schema_user_id'] = usuario.pk
        session.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

    def crear_recibo(self, apartamento=None):
        return Recibo.objects.create(
            tipo_servicio=self.servicio,
            periodo='2026-11',
            fecha_emision=date(2026, 11, 1),
            estado_recibo=self.estado_pendiente,
            apartamento=apartamento or self.apartamento,
        )

    def test_staff_crea_recibo_pendiente_desde_modal_sin_campo_estado(self):
        self.login_schema_user(self.admin)
        response = self.client.get('/administrador/modulo/recibos/nuevo/?modal=1')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('estado_recibo', response.context['form'].fields)
        self.assertNotIn('valor', response.context['form'].fields)
        self.assertNotIn('fecha_vencimiento', response.context['form'].fields)
        self.assertEqual(
            list(response.context['form'].fields['apartamento'].queryset),
            [self.apartamento],
        )

        response = self.client.post(
            '/administrador/modulo/recibos/nuevo/?modal=1',
            {
                'modal': '1',
                'tipo_servicio': str(self.servicio.pk),
                'apartamento': str(self.apartamento.pk),
                'periodo': '2026-11',
                'fecha_emision': timezone.localdate().isoformat(),
                'estado_recibo': str(self.estado_pagado.pk),
            },
        )

        self.assertEqual(response.status_code, 302)
        recibo = Recibo.objects.get()
        self.assertEqual(recibo.estado_recibo.nombre, 'Pendiente')
        self.assertIsNone(recibo.valor)
        self.assertIsNone(recibo.fecha_vencimiento)
        response = self.client.post(
            '/administrador/modulo/recibos/nuevo/?modal=1',
            {
                'modal': '1',
                'tipo_servicio': str(self.servicio.pk),
                'apartamento': str(self.apartamento.pk),
                'periodo': '2026-11',
                'fecha_emision': timezone.localdate().isoformat(),
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Recibo.objects.count(), 1)

    def test_residente_marca_recibo_pagado_con_fecha_y_no_accede_a_otro_apartamento(self):
        recibo = self.crear_recibo()
        self.login_schema_user(self.residente)

        response = self.client.post(f'/residente/modulo/recibos/{recibo.pk}/pagar/')
        self.assertEqual(response.status_code, 302)
        recibo.refresh_from_db()
        self.assertEqual(recibo.estado_recibo.nombre, 'Pagado')
        self.assertEqual(recibo.fecha_pago, timezone.localdate())

        residente_response = self.client.get('/residente/modulo/recibos/')
        self.assertContains(residente_response, 'Pagado')
        self.assertContains(
            residente_response,
            timezone.localdate().strftime('%d/%m/%Y'),
        )
        self.login_schema_user(self.admin)
        admin_response = self.client.get('/administrador/modulo/recibos/')
        self.assertContains(admin_response, 'Fecha de pago')
        self.assertContains(admin_response, timezone.localdate().strftime('%d/%m/%Y'))
        self.login_schema_user(self.vigilante)
        vigilante_response = self.client.get('/vigilante/modulo/recibos/')
        self.assertContains(vigilante_response, timezone.localdate().strftime('%d/%m/%Y'))

        recibo_ajeno = self.crear_recibo(self.otro_apartamento)
        self.login_schema_user(self.residente)
        response = self.client.post(
            f'/residente/modulo/recibos/{recibo_ajeno.pk}/pagar/',
        )
        self.assertEqual(response.status_code, 403)

    def test_registro_masivo_crea_solo_recibos_asignados_y_omite_duplicados(self):
        ApartamentoPersona.objects.create(
            persona=self.persona_residente,
            apartamento=self.otro_apartamento,
            tipo_residente=self.tipo_propietario,
            fecha_ingreso=date(2024, 1, 1),
        )
        apartamento_adicional = Apartamento.objects.create(
            torre=self.torre,
            numero_apartamento='204',
            piso=2,
            activo=True,
        )
        ApartamentoPersona.objects.create(
            persona=self.persona_residente,
            apartamento=apartamento_adicional,
            tipo_residente=self.tipo_propietario,
            fecha_ingreso=date(2024, 1, 1),
        )
        apartamento_sin_asignar = Apartamento.objects.create(
            torre=self.torre,
            numero_apartamento='203',
            piso=2,
            activo=True,
        )
        self.crear_recibo(self.apartamento)
        datos = {
            'torre': str(self.torre.pk),
            'tipo_servicio': str(self.servicio.pk),
            'periodo': '2026-11',
            'fecha_emision': timezone.localdate().isoformat(),
        }

        self.login_schema_user(self.admin)
        response = self.client.get('/administrador/modulo/recibos/masivo/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.context['form'].fields),
            {'torre', 'tipo_servicio', 'periodo', 'fecha_emision'},
        )
        with patch('apps.core.vistas.recibos.schedule_receipt_created_email') as notify:
            response = self.client.post(
                '/administrador/modulo/recibos/masivo/',
                datos,
            )
        self.assertEqual(response.status_code, 302)
        recibo_nuevo = Recibo.objects.get(apartamento=self.otro_apartamento)
        recibo_adicional = Recibo.objects.get(apartamento=apartamento_adicional)
        self.assertEqual(recibo_nuevo.estado_recibo.nombre, 'Pendiente')
        self.assertEqual(recibo_nuevo.fecha_emision, timezone.localdate())
        self.assertIsNone(recibo_nuevo.valor)
        self.assertIsNone(recibo_nuevo.fecha_vencimiento)
        self.assertFalse(Recibo.objects.filter(apartamento=apartamento_sin_asignar).exists())
        self.assertEqual(notify.call_count, 2)
        self.assertCountEqual(
            [call.args[0] for call in notify.call_args_list],
            [recibo_nuevo.pk, recibo_adicional.pk],
        )

        self.login_schema_user(self.vigilante)
        self.assertEqual(
            self.client.get('/vigilante/modulo/recibos/masivo/').status_code,
            200,
        )
        response = self.client.post('/vigilante/modulo/recibos/masivo/', datos)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Recibo.objects.count(), 3)

    def test_filtros_y_listados_de_recibos_sin_valor_ni_vencimiento(self):
        recibo_esperado = self.crear_recibo()
        servicio_gas = TipoServicio.objects.create(nombre='Gas')
        otro_recibo = Recibo.objects.create(
            tipo_servicio=servicio_gas,
            periodo='2026-12',
            fecha_emision=date(2026, 12, 1),
            estado_recibo=self.estado_pagado,
            apartamento=self.otro_apartamento,
        )
        filtros = {
            'recibo_servicio': str(self.servicio.pk),
            'recibo_estado': 'Pendiente',
            'recibo_torre': str(self.torre.pk),
        }

        self.login_schema_user(self.admin)
        response = self.client.get('/administrador/modulo/recibos/', filtros)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row['item'].pk for row in response.context['rows']], [recibo_esperado.pk])
        self.assertContains(response, '<th>Fecha de llegada</th>')
        self.assertContains(response, '<th>Fecha de pago</th>')
        self.assertContains(response, '<th>Estado</th>')
        self.assertNotContains(response, 'Vencimiento')
        self.assertNotContains(response, 'Valor')
        self.assertContains(response, 'Torre recibos - 201')

        self.login_schema_user(self.residente)
        response = self.client.get('/residente/modulo/recibos/', {
            'recibo_estado': 'Pendiente',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row['item'].pk for row in response.context['rows']], [recibo_esperado.pk])
        self.assertNotIn(otro_recibo.pk, [row['item'].pk for row in response.context['rows']])

    def test_filtros_de_mes_y_anio_se_aplican_al_listado_y_al_pdf(self):
        recibo_noviembre = self.crear_recibo()
        recibo_diciembre = Recibo.objects.create(
            tipo_servicio=self.servicio,
            periodo='2026-12',
            fecha_emision=date(2026, 12, 1),
            estado_recibo=self.estado_pagado,
            apartamento=self.apartamento,
        )
        recibo_anio_anterior = Recibo.objects.create(
            tipo_servicio=self.servicio,
            periodo='2025-11',
            fecha_emision=date(2025, 11, 1),
            estado_recibo=self.estado_pendiente,
            apartamento=self.apartamento,
        )
        filtros = {
            'recibo_mes': '11',
            'recibo_anio': '2026',
            'recibo_estado': 'Pendiente',
        }
        self.login_schema_user(self.admin)

        listado = self.client.get('/administrador/modulo/recibos/', filtros)

        self.assertEqual(listado.status_code, 200)
        self.assertEqual(
            [row['item'].pk for row in listado.context['rows']],
            [recibo_noviembre.pk],
        )
        self.assertContains(listado, 'name="recibo_mes"')
        self.assertContains(listado, 'name="recibo_anio"')

        with patch(
            'apps.core.vistas.reportes.generar_reporte_pdf',
            return_value=HttpResponse(b'%PDF-test', content_type='application/pdf'),
        ) as generar_pdf:
            response = self.client.get(
                '/administrador/modulo/recibos/reporte.pdf',
                filtros,
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [obj.pk for obj in generar_pdf.call_args.args[3]],
            [recibo_noviembre.pk],
        )
        self.assertEqual(
            generar_pdf.call_args.kwargs['filtros'],
            [
                ('Estado del recibo', 'Pendiente'),
                ('Mes de emisión', 'Noviembre'),
                ('Año de emisión', '2026'),
            ],
        )
        self.assertNotIn(
            recibo_diciembre.pk,
            [obj.pk for obj in generar_pdf.call_args.args[3]],
        )
        self.assertNotIn(
            recibo_anio_anterior.pk,
            [obj.pk for obj in generar_pdf.call_args.args[3]],
        )
