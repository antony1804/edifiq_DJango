from datetime import date, timedelta

from apps.core.formularios.paquetes import PaqueteForm
from apps.core.formularios.recibos import RecibosMasivosForm
from apps.core.models import EstadoPaquete, TipoServicio
from apps.core.pruebas.base import BasePruebasResidenciales
from django.utils import timezone


class RestriccionesFechasFormulariosTests(BasePruebasResidenciales):
    def setUp(self):
        super().setUp()
        self.estado_paquete = EstadoPaquete.objects.create(nombre='Recibido')
        self.servicio = TipoServicio.objects.create(nombre='Agua')

    def _recibo_form(self, fecha, periodo=None):
        return RecibosMasivosForm(data={
            'torre': self.a1.torre_id,
            'tipo_servicio': self.servicio.pk,
            'periodo': periodo or timezone.localdate().strftime('%Y-%m'),
            'fecha_emision': fecha.isoformat(),
        })

    def _paquete_form(self, fecha_recepcion, descripcion=None):
        return PaqueteForm(data={
            'descripcion': descripcion or 'Paquete con documentos para la residencia.',
            'remitente': 'Transportadora Delta',
            'apartamento': self.a1.pk,
            'estado_paquete': self.estado_paquete.pk,
            'fecha_recepcion': fecha_recepcion,
        })

    def test_receipt_dates_allow_14_days_back_through_2_months_ahead(self):
        form = RecibosMasivosForm()
        minimo = date.fromisoformat(form.fields['fecha_emision'].widget.attrs['min'])
        maximo = date.fromisoformat(form.fields['fecha_emision'].widget.attrs['max'])

        for fecha in (minimo, maximo):
            bound_form = self._recibo_form(fecha)
            self.assertTrue(bound_form.is_valid(), bound_form.errors)

        before_minimum = self._recibo_form(minimo - timedelta(days=1))
        after_maximum = self._recibo_form(maximo + timedelta(days=1))
        self.assertFalse(before_minimum.is_valid())
        self.assertIn('fecha_emision', before_minimum.errors)
        self.assertFalse(after_maximum.is_valid())
        self.assertIn('fecha_emision', after_maximum.errors)

    def test_receipt_period_requires_year_and_month(self):
        form = self._recibo_form(timezone.localdate(), periodo='diciembre')

        self.assertFalse(form.is_valid())
        self.assertIn('periodo', form.errors)

    def test_package_arrival_is_limited_to_last_7_days_and_not_future(self):
        form = PaqueteForm()
        minimo = form.fields['fecha_recepcion'].widget.attrs['min']
        maximo = form.fields['fecha_recepcion'].widget.attrs['max']

        for fecha in (minimo, maximo):
            bound_form = self._paquete_form(fecha)
            self.assertTrue(bound_form.is_valid(), bound_form.errors)

        ahora = timezone.localtime(timezone.now())
        demasiado_antigua = (ahora - timedelta(days=8)).strftime('%Y-%m-%dT%H:%M')
        fecha_futura = (ahora + timedelta(days=1)).strftime('%Y-%m-%dT%H:%M')
        old_form = self._paquete_form(demasiado_antigua)
        future_form = self._paquete_form(fecha_futura)
        self.assertFalse(old_form.is_valid())
        self.assertIn('fecha_recepcion', old_form.errors)
        self.assertFalse(future_form.is_valid())
        self.assertIn('fecha_recepcion', future_form.errors)

    def test_package_description_accepts_up_to_255_characters(self):
        descripcion = ('Paquete con documentos para la residencia. ' * 6)[:255]
        form = self._paquete_form(
            timezone.localtime(timezone.now()).strftime('%Y-%m-%dT%H:%M'),
            descripcion=descripcion,
        )

        self.assertEqual(len(descripcion), 255)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.fields['descripcion'].max_length, 255)
