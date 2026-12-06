from django import forms
from django.test import TestCase

from apps.core.forms import LoginForm
from apps.core.formularios.validacion import ValidatedForm


class ContactForm(ValidatedForm):
    nombres = forms.CharField(max_length=100)
    apellidos = forms.CharField(max_length=150)
    username = forms.CharField(max_length=100)
    numero_documento = forms.CharField(required=False)
    telefono = forms.CharField(required=False)
    correo = forms.EmailField(required=False, max_length=254)


class ReservationLimitsForm(ValidatedForm):
    piso = forms.IntegerField()
    cantidad_invitados = forms.IntegerField()
    descripcion = forms.CharField()


class InputValidationTests(TestCase):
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
        self.assertEqual(form.fields['nombres'].max_length, 50)
        self.assertEqual(form.fields['apellidos'].max_length, 100)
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
            ({'nombres': 'N' * 51}, 'nombres'),
            ({'apellidos': 'A' * 101}, 'apellidos'),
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

    def test_numeric_limits_and_unbounded_text_fields_get_maximums(self):
        form = ReservationLimitsForm(data={
            'piso': '100',
            'cantidad_invitados': '100',
            'descripcion': 'x' * 500,
        })
        self.assertTrue(form.is_valid(), form.errors)

        too_many = ReservationLimitsForm(data={
            'piso': '101',
            'cantidad_invitados': '101',
            'descripcion': 'x' * 501,
        })
        self.assertFalse(too_many.is_valid())
        self.assertIn('piso', too_many.errors)
        self.assertIn('cantidad_invitados', too_many.errors)
        self.assertIn('descripcion', too_many.errors)
