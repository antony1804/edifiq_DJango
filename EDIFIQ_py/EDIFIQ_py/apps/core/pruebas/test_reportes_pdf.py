from django.test import SimpleTestCase

from apps.core.servicios.reportes_pdf import _calcular_anchos_columnas


class ReportesPdfTests(SimpleTestCase):
    def test_column_widths_grow_to_fit_longer_values(self):
        available_width = 600
        short_values = [
            ['ID', '1'],
            ['Nombre', 'Ana'],
            ['Descripción', 'Paquete'],
        ]
        long_name_values = [
            ['ID', '1'],
            ['Nombre', 'Alejandra Rodríguez'],
            ['Descripción', 'Paquete'],
        ]
        long_description_values = [
            ['ID', '1'],
            ['Nombre', 'Ana'],
            ['Descripción', 'Paquete con documentos y artículos personales'],
        ]

        short_widths = _calcular_anchos_columnas(
            short_values,
            available_width,
        )
        long_name_widths = _calcular_anchos_columnas(
            long_name_values,
            available_width,
        )
        long_description_widths = _calcular_anchos_columnas(
            long_description_values,
            available_width,
        )

        self.assertGreater(long_name_widths[1], short_widths[1])
        self.assertGreater(long_description_widths[2], short_widths[2])
        self.assertAlmostEqual(sum(long_name_widths), available_width)
