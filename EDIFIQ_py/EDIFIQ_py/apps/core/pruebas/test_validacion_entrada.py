from django import forms
from django.test import TestCase

from apps.core.forms import LoginForm
from apps.core.formularios.validacion import ValidatedForm
from apps.core.validaciones_documento import mensaje_validacion_documento


class ContactForm(ValidatedForm):
    nombres = forms.CharField(max_length=100)
    apellidos = forms.CharField(max_length=150)
    username = forms.CharField(max_length=100)
    numero_documento = forms.CharField(required=False)
    telefono = forms.CharField(required=False)
    correo = forms.EmailField(required=False, max_length=254)
    descripcion = forms.CharField(required=False, max_length=400)


class ReservationLimitsForm(ValidatedForm):
    piso = forms.IntegerField()
    cantidad_invitados = forms.IntegerField()
    descripcion = forms.CharField()


class InputValidationTests(TestCase):
    def test_document_types_enforce_their_individual_formats(self):
        valid_documents = (
            ('CC', '123456'),
            ('CE', '1234567890'),
            ('NIT', '123456789'),
            ('NIT', '1234567890'),
            ('PA', 'AB1234'),
            ('PA', 'ABC123XYZ98765432101'),
            ('TI', '123456'),
        )
        for document_type, number in valid_documents:
            with self.subTest(document_type=document_type, number=number):
                self.assertIsNone(
                    mensaje_validacion_documento(document_type, number)
                )

        invalid_documents = (
            ('CC', '12345'),
            ('CE', 'ABC123'),
            ('NIT', '12345678'),
            ('NIT', '12.345.678-9'),
            ('PA', 'AB12'),
            ('PA', 'PASS-123'),
            ('TI', '12345678901'),
        )
        for document_type, number in invalid_documents:
            with self.subTest(document_type=document_type, number=number):
                self.assertIsNotNone(
                    mensaje_validacion_documento(document_type, number)
                )

    def test_login_fields_are_validated_and_have_maximum_lengths(self):
        form = LoginForm(data={
            'username': 'anton_123',
            'password': 'Clave de prueba',
        })

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.fields['username'].max_length, 50)
        self.assertEqual(form.fields['password'].max_length, 128)
        self.assertEqual(form.fields['username'].widget.attrs['maxlength'], 50)

        invalid = LoginForm(data={
            'username': 'usuario con espacios',
            'password': 'clave',
        })
        self.assertFalse(invalid.is_valid())
        self.assertIn('username', invalid.errors)

    def test_names_allow_accents_spaces_hyphens_and_apostrophes(self):
        form = ContactForm(data={
            'nombres': "María José O'Neil",
            'apellidos': 'Pérez Gómez',
            'username': 'maria.jose_7',
            'telefono': '3001234567',
            'correo': 'maria@example.com',
        })

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.fields['nombres'].max_length, 35)
        self.assertEqual(form.fields['apellidos'].max_length, 35)
        self.assertEqual(form.fields['correo'].max_length, 100)
        self.assertEqual(form.fields['nombres'].widget.attrs['minlength'], 2)
        self.assertEqual(form.fields['telefono'].widget.attrs['minlength'], 10)

    def test_names_and_usernames_reject_invalid_characters(self):
        form = ContactForm(data={
            'nombres': 'María2',
            'apellidos': 'Pérez',
            'username': 'usuario con espacios',
            'telefono': '',
            'correo': '',
        })

        self.assertFalse(form.is_valid())
        self.assertIn('nombres', form.errors)
        self.assertIn('username', form.errors)

    def test_document_names_phone_and_email_reject_mixed_invalid_values(self):
        form = ContactForm(data={
            'numero_documento': '123ABC',
            'nombres': 'María2',
            'apellidos': 'Pérez',
            'username': 'maria',
            'telefono': '30012',
            'correo': 'maria-sin-arroba',
        })

        self.assertFalse(form.is_valid())
        self.assertIn('numero_documento', form.errors)
        self.assertIn('nombres', form.errors)
        self.assertIn('telefono', form.errors)
        self.assertIn('correo', form.errors)

    def test_numeric_fields_reject_letters_and_enforce_length(self):
        form = ContactForm(data={
            'nombres': 'María',
            'apellidos': 'Pérez',
            'username': 'maria',
            'telefono': '30012abc',
            'correo': '',
        })

        self.assertFalse(form.is_valid())
        self.assertIn('telefono', form.errors)

        form = ContactForm(data={
            'nombres': 'María',
            'apellidos': 'Pérez',
            'username': 'maria',
            'telefono': '12345678901',
            'correo': '',
        })

        self.assertFalse(form.is_valid())
        self.assertIn('telefono', form.errors)

        form = ContactForm(data={
            'nombres': 'María',
            'apellidos': 'Pérez',
            'username': 'maria',
            'telefono': '300123456',
            'correo': '',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('telefono', form.errors)

    def test_names_phone_and_email_limits_are_enforced(self):
        cases = [
            ({'nombres': 'A'}, 'nombres'),
            ({'nombres': 'M' * 36}, 'nombres'),
            ({'apellidos': 'P' * 36}, 'apellidos'),
            ({'telefono': '3001234567', 'correo': 'correo-invalido'}, 'correo'),
            ({'telefono': '3001234567', 'correo': 'a' * 91 + '@example.com'}, 'correo'),
        ]
        base = {
            'nombres': 'María',
            'apellidos': 'Pérez',
            'username': 'maria',
            'telefono': '3001234567',
            'correo': 'maria@example.com',
        }
        for overrides, invalid_field in cases:
            data = {**base, **overrides}
            form = ContactForm(data=data)
            self.assertFalse(form.is_valid())
            self.assertIn(invalid_field, form.errors)

    def test_free_text_rejects_gibberish_and_caps_descriptions_at_255(self):
        gibberish = ContactForm(data={
            'nombres': 'gkjfkjdfkjkjf',
            'apellidos': 'Pérez',
            'username': 'maria',
            'telefono': '',
            'correo': '',
        })

        self.assertFalse(gibberish.is_valid())
        self.assertIn('nombres', gibberish.errors)

        gibberish_description = ContactForm(data={
            'nombres': 'María',
            'apellidos': 'Pérez',
            'username': 'maria',
            'telefono': '',
            'correo': '',
            'descripcion': 'gkjfkjdfkjkjf',
        })
        self.assertFalse(gibberish_description.is_valid())
        self.assertIn('descripcion', gibberish_description.errors)

        descripcion = ('Paquete con documentos para el apartamento. ' * 6)[:255]
        form = ContactForm(data={
            'nombres': 'María',
            'apellidos': 'Pérez',
            'username': 'maria',
            'telefono': '',
            'correo': '',
            'descripcion': descripcion,
        })
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.fields['descripcion'].max_length, 255)
        self.assertEqual(form.fields['descripcion'].widget.attrs['maxlength'], 255)

        too_long = ContactForm(data={
            'nombres': 'María',
            'apellidos': 'Pérez',
            'username': 'maria',
            'telefono': '',
            'correo': '',
            'descripcion': descripcion + 'x',
        })
        self.assertFalse(too_long.is_valid())
        self.assertIn('descripcion', too_long.errors)

    def test_numeric_limits_and_descriptions_are_validated(self):
        form = ReservationLimitsForm(data={
            'piso': '100',
            'cantidad_invitados': '100',
            'descripcion': 'Paquete con libros y documentos para el apartamento.',
        })
        self.assertTrue(form.is_valid(), form.errors)

        too_many = ReservationLimitsForm(data={
            'piso': '101',
            'cantidad_invitados': '101',
            'descripcion': 'Paquete con libros y documentos para el apartamento.' * 6,
        })
        self.assertFalse(too_many.is_valid())
        self.assertIn('piso', too_many.errors)
        self.assertIn('cantidad_invitados', too_many.errors)
        self.assertIn('descripcion', too_many.errors)
