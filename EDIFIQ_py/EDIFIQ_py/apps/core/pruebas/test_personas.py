from apps.core.pruebas.base import BasePruebasResidenciales


class PersonasTests(BasePruebasResidenciales):
    def test_administrador_crea_persona_desde_modal_y_rechaza_datos_invalidos(self):

        self.login_schema_user(self.admin_user)



        listing = self.client.get('/administrador/modulo/personas/')

        self.assertEqual(listing.status_code, 200)

        self.assertContains(listing, 'js-open-persona-form')

        self.assertContains(

            listing,

            'data-modal-url="/administrador/modulo/personas/nuevo/?modal=1"',

        )



        modal_url = '/administrador/modulo/personas/nuevo/?modal=1'

        modal = self.client.get(modal_url)

        self.assertEqual(modal.status_code, 200)

        self.assertContains(modal, 'Registrar persona')

        self.assertContains(modal, 'action="/administrador/modulo/personas/nuevo/?modal=1"')



        invalid = self.client.post(modal_url, {

            'modal': '1',

            'tipo_documento': self.tipo_doc.pk,

            'numero_documento': '1234abc',

            'nombres': 'María2',

            'apellidos': 'Pérez',

            'telefono': '300123456',

            'correo': 'correo-invalido',

        })

        self.assertEqual(invalid.status_code, 400)

        errors = invalid.context['form'].errors

        for field in ('numero_documento', 'nombres', 'telefono', 'correo'):

            self.assertIn(field, errors)
