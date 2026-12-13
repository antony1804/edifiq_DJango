from datetime import date
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook, load_workbook

from apps.core.pruebas.base import BasePruebasResidenciales
from apps.personas.models import Persona
from apps.residentes.models import ApartamentoPersona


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

    def test_carga_masiva_de_apartamentos_fue_retirada(self):
        self.login_schema_user(self.admin_user)
        listado = self.client.get('/administrador/modulo/apartamentos/')
        self.assertEqual(listado.status_code, 200)
        self.assertNotContains(listado, 'carga_masiva_apartamentos')

        carga = self.client.get('/administrador/modulo/apartamentos/carga-masiva/')
        plantilla = self.client.get('/administrador/modulo/apartamentos/plantilla.xlsx')
        self.assertEqual(carga.status_code, 404)
        self.assertEqual(plantilla.status_code, 404)
