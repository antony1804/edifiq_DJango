import re
import unicodedata

from django import forms
from django.core.validators import (
    MaxLengthValidator,
    MaxValueValidator,
    MinLengthValidator,
    MinValueValidator,
)

NAME_PATTERN = re.compile(r"[^\W\d_]+(?:[ '\u2019-][^\W\d_]+)*", re.UNICODE)
NUMERIC_FIELDS = {'numero_documento', 'telefono', 'documento_visitante'}
NAME_FIELDS = {'nombres', 'apellidos', 'nombre_visitante'}
FIELD_LENGTHS = {
    'username': 50,
    'password': 128,
    'password1': 128,
    'password2': 128,
    'current_password': 128,
    'new_password': 128,
    'confirm_new_password': 128,
    'documento_visitante': 10,
    'numero_documento': 10,
    'telefono': 10,
    'nombres': 50,
    'apellidos': 100,
    'correo': 100,
    'observacion': 200,
}
INTEGER_BOUNDS = {
    'piso': (1, 100),
    'cantidad_invitados': (0, 100),
}


def validar_nombre_persona(value):
    normalized = unicodedata.normalize('NFC', value.strip())
    if not NAME_PATTERN.fullmatch(normalized):
        raise forms.ValidationError(
            'Usa solo letras, espacios, guiones o apóstrofos; no ingreses números.',
            code='invalid_person_name',
        )


def validar_nombre_usuario(value):
    if not value or any(
        not (character.isalnum() or character in '._-')
        for character in value
    ):
        raise forms.ValidationError(
            'El usuario solo puede contener letras, números, punto, guion y guion bajo.',
            code='invalid_username',
        )


def validar_digitos(value):
    if value and not all('0' <= character <= '9' for character in value):
        raise forms.ValidationError(
            'Ingresa solo dígitos numéricos.',
            code='invalid_digits',
        )


def validar_telefono(value):
    if value and len(value) != 10:
        raise forms.ValidationError(
            'El teléfono debe tener exactamente 10 dígitos.',
            code='invalid_phone_length',
        )


def validar_correo(value):
    if value:
        forms.EmailField().clean(value)


class InputValidationMixin:
    """Aplica validaciones compartidas y límites HTML/servidor a los formularios."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field, forms.CharField):
                max_length = FIELD_LENGTHS.get(name, field.max_length or 500)
                if field.max_length is None or max_length < field.max_length:
                    field.max_length = max_length
                    field.validators.append(MaxLengthValidator(max_length))
                field.widget.attrs['maxlength'] = max_length

                if name in NAME_FIELDS and not field.disabled:
                    field.min_length = max(field.min_length or 2, 2)
                    field.validators.append(MinLengthValidator(field.min_length))
                    field.validators.append(validar_nombre_persona)
                    field.widget.attrs.update({
                        'minlength': field.min_length,
                        'data-input-filter': 'letters',
                        'autocomplete': 'name',
                        'pattern': "[A-Za-zÀ-ÖØ-öø-ÿ'’ -]+",
                        'title': 'Ingresa al menos 2 letras; usa solo letras, espacios, guiones o apóstrofos.',
                    })
                elif name == 'username':
                    field.validators.append(validar_nombre_usuario)
                    field.widget.attrs['autocomplete'] = 'username'
                elif name in NUMERIC_FIELDS:
                    field.validators.append(validar_digitos)
                    if name == 'telefono':
                        field.min_length = max(field.min_length or 10, 10)
                        field.validators.append(MinLengthValidator(field.min_length))
                        field.validators.append(validar_telefono)
                        field.widget.attrs['minlength'] = field.min_length
                    elif name == 'numero_documento':
                        field.min_length = max(field.min_length or 1, 1)
                        field.validators.append(MinLengthValidator(field.min_length))
                        field.widget.attrs['minlength'] = field.min_length
                    field.widget.attrs.update({
                        'inputmode': 'numeric',
                        'data-input-filter': 'digits',
                        'pattern': '[0-9]{10}' if name == 'telefono' else '[0-9]{1,10}',
                        'title': 'Ingresa solo dígitos numéricos.',
                    })
                elif name == 'correo':
                    field.validators.append(validar_correo)
                    field.widget.attrs['type'] = 'email'
                    field.widget.attrs['autocomplete'] = 'email'

            if isinstance(field, forms.IntegerField) and name in INTEGER_BOUNDS:
                minimum, maximum = INTEGER_BOUNDS[name]
                field.min_value = max(field.min_value or minimum, minimum)
                field.max_value = min(field.max_value or maximum, maximum)
                field.validators.extend([
                    MinValueValidator(field.min_value),
                    MaxValueValidator(field.max_value),
                ])
                field.widget.attrs.update({
                    'min': field.min_value,
                    'max': field.max_value,
                    'step': 1,
                })

            if isinstance(field, forms.DecimalField):
                attributes = {'step': '0.01'}
                if field.min_value is not None:
                    attributes['min'] = str(field.min_value)
                if field.max_digits is not None:
                    integer_digits = field.max_digits - (field.decimal_places or 0)
                    decimal_digits = field.decimal_places or 0
                    maximum = '9' * integer_digits
                    if decimal_digits:
                        maximum += '.' + ('9' * decimal_digits)
                    attributes['max'] = maximum
                field.widget.attrs.update(attributes)


class ValidatedForm(InputValidationMixin, forms.Form):
    pass


class ValidatedModelForm(InputValidationMixin, forms.ModelForm):
    pass
