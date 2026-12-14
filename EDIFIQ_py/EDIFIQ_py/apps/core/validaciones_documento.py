import re


_DOCUMENT_RULES = {
    'CC': (
        re.compile(r'[0-9]{6,10}'),
        'La cédula de ciudadanía debe tener entre 6 y 10 dígitos.',
    ),
    'CE': (
        re.compile(r'[0-9]{6,10}'),
        'La cédula de extranjería debe tener entre 6 y 10 dígitos.',
    ),
    'NIT': (
        re.compile(r'[0-9]{9,10}'),
        'El NIT debe tener entre 9 y 10 dígitos, sin puntos ni guiones.',
    ),
    'PA': (
        re.compile(r'[A-Za-z0-9]{6,20}'),
        'El pasaporte debe tener entre 6 y 20 letras o números.',
    ),
    'TI': (
        re.compile(r'[0-9]{6,10}'),
        'La tarjeta de identidad debe tener entre 6 y 10 dígitos.',
    ),
}


def mensaje_validacion_documento(tipo_documento, numero_documento):
    codigo = (
        getattr(tipo_documento, 'abreviatura', tipo_documento) or ''
    ).strip().upper()
    regla = _DOCUMENT_RULES.get(codigo)
    if regla is None:
        return 'Selecciona un tipo de documento válido.'
    patron, mensaje = regla
    if not patron.fullmatch((numero_documento or '').strip()):
        return mensaje
    return None
