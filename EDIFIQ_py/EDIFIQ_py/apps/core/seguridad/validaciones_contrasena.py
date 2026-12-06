from django.core.exceptions import ValidationError


AYUDA_CONTRASENA = 'Verifica los requisitos de seguridad mientras escribes.'


class LongitudMinimaContrasenaValidator:
    def validate(self, password, user=None):
        if len(password) < 8:
            raise ValidationError(
                'La contraseña debe tener al menos 8 caracteres.',
                code='password_too_short',
            )

    def get_help_text(self):
        return 'La contraseña debe tener al menos 8 caracteres.'


class MayusculaContrasenaValidator:
    def validate(self, password, user=None):
        if not any(character.isupper() for character in password):
            raise ValidationError(
                'La contraseña debe incluir al menos una letra mayúscula.',
                code='password_no_uppercase',
            )

    def get_help_text(self):
        return 'La contraseña debe incluir al menos una letra mayúscula.'


class CaracterEspecialContrasenaValidator:
    def validate(self, password, user=None):
        if not any(
            not character.isalnum() and not character.isspace()
            for character in password
        ):
            raise ValidationError(
                'La contraseña debe incluir al menos un carácter especial.',
                code='password_no_special_character',
            )

    def get_help_text(self):
        return 'La contraseña debe incluir al menos un carácter especial.'
