from datetime import date
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook, load_workbook

from apps.core.models import Rol, Usuario
from apps.core.pruebas.base import BasePruebasResidenciales
from apps.core.seguridad.autenticacion_esquema import set_schema_password
from apps.personas.models import Persona
from apps.residentes.models import Apartamento, ApartamentoPersona


class ImportacionesMasivasTests(BasePruebasResidenciales):
    def crear_archivo_excel(self, encabezados, filas, nombre='datos.xlsx'):
        libro = Workbook()
        hoja = libro.active
        hoja.title = 'Datos'
        hoja.append(encabezados)
        for fila in filas:
            hoja.append(fila)
        contenido = BytesIO()
        libro.save(contenido)
        libro.close()
        return SimpleUploadedFile(
            nombre,
            contenido.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )

    def test_descarga_plantilla_personas_y_muestra_formulario(self):
        self.login_schema_user(self.admin_user)

        formulario = self.client.get('/administrador/modulo/personas/carga-masiva/')
        self.assertEqual(formulario.status_code, 200)
        self.assertContains(formulario, 'Descargar plantilla Excel')

        descarga = self.client.get('/administrador/modulo/personas/plantilla.xlsx')
        self.assertEqual(descarga.status_code, 200)
        self.assertIn('attachment; filename="plantilla_personas_edifiq.xlsx"', descarga['Content-Disposition'])

        libro = load_workbook(BytesIO(descarga.content), read_only=True, data_only=True)
        self.assertEqual(
            tuple(cell.value for cell in libro['Datos'][1]),
            (
                'tipo_documento', 'numero_documento', 'nombres', 'apellidos',
                'telefono', 'correo', 'torre', 'numero_apartamento',
                'tipo_residente', 'fecha_ingreso',
            ),
        )
        libro.close()

    def test_importa_personas_actualiza_duplicado_y_crea_asignacion(self):
        self.login_schema_user(self.admin_user)
        ApartamentoPersona.objects.filter(
            persona=self.propietario,
            apartamento=self.a1,
        ).update(fecha_salida=date(2025, 1, 1))

        archivo = self.crear_archivo_excel(
            (
                'tipo_documento', 'numero_documento', 'nombres', 'apellidos',
                'telefono', 'correo', 'torre', 'numero_apartamento',
                'tipo_residente', 'fecha_ingreso',
            ),
            (
                (
                    'CC', '100000001', 'Propietario Actualizado', 'Uno',
                    '3001234567', 'ACTUALIZADO@example.com', 'Torre pruebas',
                    '101', 'Propietario', date(2025, 2, 3),
                ),
                (
                    'CC', '100000004', 'Persona Nueva', 'Cuatro',
                    '3001234568', 'nueva@example.com', 'Torre pruebas',
                    '102', 'Arrendatario', date(2025, 2, 4),
                ),
            ),
        )
        response = self.client.post(
            '/administrador/modulo/personas/carga-masiva/',
            {'archivo': archivo},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Importación completada')
        self.propietario.refresh_from_db()
        self.assertEqual(self.propietario.nombres, 'Propietario Actualizado')
        self.assertEqual(self.propietario.correo, 'actualizado@example.com')

        asignacion_existente = ApartamentoPersona.objects.get(
            persona=self.propietario,
            apartamento=self.a1,
        )
        self.assertEqual(asignacion_existente.fecha_ingreso, date(2025, 2, 3))
        self.assertIsNone(asignacion_existente.fecha_salida)

        persona_nueva = Persona.objects.get(numero_documento='100000004')
        self.assertTrue(ApartamentoPersona.objects.filter(
            persona=persona_nueva,
            apartamento=self.a2,
            tipo_residente=self.tipo_arr,
        ).exists())
        self.assertContains(response, 'Personas creadas')
        self.assertContains(response, 'Asignaciones creadas')

    def test_importa_apartamentos_y_no_guarda_filas_si_una_es_invalida(self):
        self.login_schema_user(self.admin_user)
        encabezados = ('torre', 'numero_apartamento', 'piso', 'activo')
        archivo_valido = self.crear_archivo_excel(
            encabezados,
            (
                ('Torre pruebas', '101', 1, 'Sí'),
                ('Torre pruebas', '103', 1, 'Sí'),
            ),
        )
        response = self.client.post(
            '/administrador/modulo/apartamentos/carga-masiva/',
            {'archivo': archivo_valido},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Apartamentos creados')
        self.assertTrue(Apartamento.objects.filter(
            torre=self.a1.torre,
            numero_apartamento='103',
        ).exists())

        archivo_invalido = self.crear_archivo_excel(
            encabezados,
            (
                ('Torre pruebas', '104', 1, 'Sí'),
                ('Torre pruebas', '105', 2, 'Sí'),
            ),
        )
        response = self.client.post(
            '/administrador/modulo/apartamentos/carga-masiva/',
            {'archivo': archivo_invalido},
        )
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'No se importaron los registros', status_code=400)
        self.assertFalse(Apartamento.objects.filter(
            torre=self.a1.torre,
            numero_apartamento='104',
        ).exists())

    def test_usuario_vigilante_no_puede_usar_cargas_masivas(self):
        rol_vigilante = Rol.objects.create(nombre='Vigilante')
        vigilante = Usuario.objects.create(
            username='vigilante_test',
            password=set_schema_password('prueba-segura-123'),
            estado_usuario=self.estado_activo,
            persona=self.familiar,
            rol=rol_vigilante,
        )
        self.login_schema_user(vigilante)

        response = self.client.get('/administrador/modulo/apartamentos/carga-masiva/')

        self.assertEqual(response.status_code, 403)
