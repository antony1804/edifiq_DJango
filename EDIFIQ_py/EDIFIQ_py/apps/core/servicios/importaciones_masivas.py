import re
import unicodedata
from datetime import date, datetime
from io import BytesIO
from zipfile import BadZipFile

from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max, Q
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
from xml.etree.ElementTree import ParseError

from apps.core.formularios.validacion import validar_nombre_persona
from apps.core.models import TipoDocumento, TipoResidente
from apps.personas.models import Persona
from apps.residentes.models import Apartamento, ApartamentoPersona, Torre

MAX_FILAS = 5000
MAX_ERRORES = 100
MAX_PISOS = 70

COLUMNAS_PERSONAS = (
    'tipo_documento',
    'numero_documento',
    'nombres',
    'apellidos',
    'telefono',
    'correo',
    'torre',
    'numero_apartamento',
    'tipo_residente',
    'fecha_ingreso',
)
COLUMNAS_APARTAMENTOS = (
    'torre',
    'numero_apartamento',
    'piso',
    'activo',
)

COLUMNAS_REQUERIDAS = {
    'personas': ('tipo_documento', 'numero_documento', 'nombres', 'apellidos'),
    'apartamentos': ('torre', 'numero_apartamento', 'piso'),
}

ALIAS_COLUMNAS = {
    'tipo_documento': {'tipo_documento', 'tipo_de_documento'},
    'numero_documento': {'numero_documento', 'numero_de_documento', 'documento'},
    'numero_apartamento': {'numero_apartamento', 'numero_de_apartamento'},
    'fecha_ingreso': {'fecha_ingreso', 'fecha_de_ingreso'},
    'tipo_residente': {'tipo_residente', 'tipo_de_residente'},
}


class ErrorImportacion(ValueError):
    def __init__(self, errores):
        self.errores = errores
        super().__init__('El archivo contiene errores y no se importó ningún registro.')


def crear_plantilla(tipo):
    if tipo == 'personas':
        columnas = COLUMNAS_PERSONAS
        instrucciones = [
            'Columnas requeridas: tipo_documento, numero_documento, nombres, apellidos.',
            'telefono y correo son opcionales.',
            'Para asignar la persona, completa torre, numero_apartamento, tipo_residente y fecha_ingreso.',
            'Si completas una columna de asignación, debes completar las cuatro.',
            'tipo_documento acepta la abreviatura o el nombre del catálogo (por ejemplo: CC).',
            'numero_documento debe contener solo dígitos; configura esa columna como Texto para conservar ceros iniciales.',
            'El tipo_residente debe existir en el catálogo, por ejemplo Propietario, Arrendatario o Familiar.',
            'fecha_ingreso acepta una fecha de Excel o el formato AAAA-MM-DD.',
            'Las personas duplicadas por tipo y número de documento actualizan sus datos.',
        ]
        filename = 'plantilla_personas_edifiq.xlsx'
    elif tipo == 'apartamentos':
        columnas = COLUMNAS_APARTAMENTOS
        instrucciones = [
            'Columnas requeridas: torre, numero_apartamento, piso.',
            'La torre debe existir previamente en EDIFIQ.',
            'El apartamento duplicado dentro de una torre actualiza su piso.',
            'activo es opcional; acepta Sí/No, Si/No, 1/0 o Verdadero/Falso.',
            'El piso debe estar entre 1 y el máximo de pisos ya registrado para la torre (máximo 70).',
        ]
        filename = 'plantilla_apartamentos_edifiq.xlsx'
    else:
        raise ValueError(f'Tipo de plantilla no reconocido: {tipo}')

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'Datos'
    sheet.append(columnas)
    sheet.freeze_panes = 'A2'
    sheet.auto_filter.ref = f'A1:{get_column_letter(len(columnas))}1'
    for cell in sheet[1]:
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='123D4A')
        cell.alignment = Alignment(horizontal='center')
    for index, column in enumerate(columnas, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = max(
            18,
            min(len(column) + 4, 30),
        )

    instructions_sheet = workbook.create_sheet('Instrucciones')
    instructions_sheet.append(['Instrucciones de importación'])
    instructions_sheet['A1'].font = Font(bold=True, color='FFFFFF')
    instructions_sheet['A1'].fill = PatternFill('solid', fgColor='123D4A')
    for instruction in instrucciones:
        instructions_sheet.append([instruction])
    instructions_sheet.column_dimensions['A'].width = 110
    instructions_sheet.freeze_panes = 'A2'

    output = BytesIO()
    workbook.save(output)
    workbook.close()
    output.seek(0)
    return filename, output.getvalue()


def importar_personas(archivo):
    filas, errores = _leer_filas(archivo, 'personas')
    personas = []
    for numero_fila, fila in filas:
        persona, errores_fila = _validar_fila_persona(numero_fila, fila)
        errores.extend(errores_fila)
        if persona is not None:
            personas.append(persona)

    _lanzar_errores_si_hay(errores)
    if not personas:
        raise ErrorImportacion(['El archivo no contiene registros para importar.'])

    resultado = {
        'filas': len(personas),
        'personas_creadas': 0,
        'personas_actualizadas': 0,
        'asignaciones_creadas': 0,
        'asignaciones_actualizadas': 0,
    }
    with transaction.atomic():
        for datos in personas:
            persona = Persona.objects.select_for_update().filter(
                tipo_documento=datos['tipo_documento'],
                numero_documento=datos['numero_documento'],
            ).first()
            if persona:
                persona.nombres = datos['nombres']
                persona.apellidos = datos['apellidos']
                persona.telefono = datos['telefono']
                persona.correo = datos['correo']
                persona.save(update_fields=[
                    'nombres',
                    'apellidos',
                    'telefono',
                    'correo',
                    'fecha_actualizacion',
                ])
                resultado['personas_actualizadas'] += 1
            else:
                persona = Persona.objects.create(
                    tipo_documento=datos['tipo_documento'],
                    numero_documento=datos['numero_documento'],
                    nombres=datos['nombres'],
                    apellidos=datos['apellidos'],
                    telefono=datos['telefono'],
                    correo=datos['correo'],
                )
                resultado['personas_creadas'] += 1

            if datos['apartamento'] is not None:
                asignacion = ApartamentoPersona.objects.select_for_update().filter(
                    apartamento=datos['apartamento'],
                    persona=persona,
                ).first()
                if asignacion:
                    asignacion.tipo_residente = datos['tipo_residente']
                    asignacion.fecha_ingreso = datos['fecha_ingreso']
                    asignacion.fecha_salida = None
                    asignacion.save(update_fields=[
                        'tipo_residente',
                        'fecha_ingreso',
                        'fecha_salida',
                    ])
                    resultado['asignaciones_actualizadas'] += 1
                else:
                    ApartamentoPersona.objects.create(
                        apartamento=datos['apartamento'],
                        persona=persona,
                        tipo_residente=datos['tipo_residente'],
                        fecha_ingreso=datos['fecha_ingreso'],
                    )
                    resultado['asignaciones_creadas'] += 1
    return resultado


def importar_apartamentos(archivo):
    filas, errores = _leer_filas(archivo, 'apartamentos')
    apartamentos = []
    for numero_fila, fila in filas:
        apartamento, errores_fila = _validar_fila_apartamento(numero_fila, fila)
        errores.extend(errores_fila)
        if apartamento is not None:
            apartamentos.append(apartamento)

    _lanzar_errores_si_hay(errores)
    if not apartamentos:
        raise ErrorImportacion(['El archivo no contiene registros para importar.'])

    resultado = {
        'filas': len(apartamentos),
        'apartamentos_creados': 0,
        'apartamentos_actualizados': 0,
    }
    with transaction.atomic():
        for datos in apartamentos:
            apartamento = Apartamento.objects.select_for_update().filter(
                torre=datos['torre'],
                numero_apartamento=datos['numero_apartamento'],
            ).first()
            if apartamento:
                apartamento.piso = datos['piso']
                update_fields = ['piso', 'fecha_actualizacion']
                if datos['activo'] is not None:
                    apartamento.activo = datos['activo']
                    update_fields.append('activo')
                apartamento.save(update_fields=update_fields)
                resultado['apartamentos_actualizados'] += 1
            else:
                Apartamento.objects.create(
                    torre=datos['torre'],
                    numero_apartamento=datos['numero_apartamento'],
                    piso=datos['piso'],
                    activo=datos['activo'] if datos['activo'] is not None else True,
                )
                resultado['apartamentos_creados'] += 1
    return resultado


def _leer_filas(archivo, tipo):
    try:
        workbook = load_workbook(archivo, read_only=True, data_only=True)
    except (BadZipFile, InvalidFileException, OSError, ParseError, ValueError):
        raise ErrorImportacion([
            'No se pudo leer el archivo. Usa una plantilla .xlsx válida de EDIFIQ.'
        ]) from None

    try:
        if not workbook.worksheets:
            raise ErrorImportacion(['El libro no contiene una hoja de datos.'])
        sheet = workbook.worksheets[0]
        if sheet.max_row and sheet.max_row > MAX_FILAS + 1:
            raise ErrorImportacion([
                f'El archivo supera el límite de {MAX_FILAS} filas de datos.'
            ])

        rows = sheet.iter_rows(values_only=True)
        header_row = next(rows, None)
        if not header_row:
            raise ErrorImportacion(['La hoja Datos está vacía.'])

        headers = [_normalizar_encabezado(value) for value in header_row]
        if not any(headers):
            raise ErrorImportacion(['La primera fila debe contener los nombres de las columnas.'])

        mapped_headers = [_columna_canonica(header) for header in headers]
        duplicate_headers = {
            header for header in mapped_headers
            if header and mapped_headers.count(header) > 1
        }
        if duplicate_headers:
            raise ErrorImportacion([
                'Hay columnas repetidas: ' + ', '.join(sorted(duplicate_headers)) + '.'
            ])

        missing = [
            column for column in COLUMNAS_REQUERIDAS[tipo]
            if column not in mapped_headers
        ]
        if missing:
            raise ErrorImportacion([
                'Faltan columnas requeridas: ' + ', '.join(missing) + '.'
            ])

        filas = []
        errores = []
        for numero_fila, values in enumerate(rows, start=2):
            if not any(_valor_texto(value) for value in values):
                continue
            if len(filas) >= MAX_FILAS:
                raise ErrorImportacion([
                    f'El archivo supera el límite de {MAX_FILAS} filas de datos.'
                ])
            filas.append((
                numero_fila,
                {
                    header: values[index] if index < len(values) else None
                    for index, header in enumerate(mapped_headers)
                    if header
                },
            ))
        return filas, errores
    finally:
        workbook.close()


def _validar_fila_persona(numero_fila, fila):
    errores = []
    tipo_documento_texto = _valor_texto(fila.get('tipo_documento'))
    tipo_documento = TipoDocumento.objects.filter(
        Q(abreviatura__iexact=tipo_documento_texto)
        | Q(nombre__iexact=tipo_documento_texto)
    ).first() if tipo_documento_texto else None
    if tipo_documento is None:
        errores.append(f'Fila {numero_fila}: tipo_documento no existe en el catálogo.')

    numero_documento = _valor_texto(fila.get('numero_documento'))
    if not re.fullmatch(r'[0-9]{1,10}', numero_documento):
        errores.append(f'Fila {numero_fila}: numero_documento debe tener entre 1 y 10 dígitos.')

    nombres = _validar_nombre(fila.get('nombres'), 'nombres', 50, numero_fila, errores)
    apellidos = _validar_nombre(fila.get('apellidos'), 'apellidos', 100, numero_fila, errores)

    telefono_texto = _valor_texto(fila.get('telefono'))
    telefono = telefono_texto or None
    if telefono and not re.fullmatch(r'[0-9]{10}', telefono):
        errores.append(f'Fila {numero_fila}: telefono debe tener exactamente 10 dígitos.')

    correo_texto = _valor_texto(fila.get('correo')).lower()
    correo = correo_texto or None
    if correo:
        try:
            forms.EmailField(max_length=100).clean(correo)
        except ValidationError:
            errores.append(f'Fila {numero_fila}: correo no tiene un formato válido (máximo 100 caracteres).')

    apartamento = None
    tipo_residente = None
    fecha_ingreso = None
    torre_texto = _valor_texto(fila.get('torre'))
    numero_apartamento = _valor_texto(fila.get('numero_apartamento'))
    tipo_residente_texto = _valor_texto(fila.get('tipo_residente'))
    fecha_ingreso_texto = _valor_texto(fila.get('fecha_ingreso'))
    has_assignment_data = any((
        torre_texto,
        numero_apartamento,
        tipo_residente_texto,
        fecha_ingreso_texto,
    ))
    if has_assignment_data:
        if not all((
            torre_texto,
            numero_apartamento,
            tipo_residente_texto,
            fila.get('fecha_ingreso') not in (None, ''),
        )):
            errores.append(
                f'Fila {numero_fila}: completa torre, numero_apartamento, '
                'tipo_residente y fecha_ingreso para asignar el apartamento.'
            )
        else:
            apartamento = Apartamento.objects.select_related('torre').filter(
                torre__nombre_torre__iexact=torre_texto,
                numero_apartamento__iexact=numero_apartamento,
                activo=True,
            ).first()
            if apartamento is None:
                errores.append(
                    f'Fila {numero_fila}: apartamento {torre_texto}-{numero_apartamento} '
                    'no existe o está inactivo.'
                )

            tipo_residente = TipoResidente.objects.filter(
                nombre__iexact=tipo_residente_texto,
            ).first()
            if tipo_residente is None:
                errores.append(
                    f'Fila {numero_fila}: tipo_residente no existe en el catálogo.'
                )

            fecha_ingreso = _leer_fecha(fila.get('fecha_ingreso'))
            if fecha_ingreso is None:
                errores.append(
                    f'Fila {numero_fila}: fecha_ingreso debe ser una fecha válida.'
                )

    if errores:
        return None, errores
    return {
        'tipo_documento': tipo_documento,
        'numero_documento': numero_documento,
        'nombres': nombres,
        'apellidos': apellidos,
        'telefono': telefono,
        'correo': correo,
        'apartamento': apartamento,
        'tipo_residente': tipo_residente,
        'fecha_ingreso': fecha_ingreso,
    }, []


def _validar_fila_apartamento(numero_fila, fila):
    errores = []
    torre_texto = _valor_texto(fila.get('torre'))
    torre = Torre.objects.filter(nombre_torre__iexact=torre_texto).first() if torre_texto else None
    if torre is None:
        errores.append(f'Fila {numero_fila}: torre no existe en EDIFIQ.')

    numero_apartamento = _valor_texto(fila.get('numero_apartamento'))
    if not numero_apartamento:
        errores.append(f'Fila {numero_fila}: numero_apartamento es obligatorio.')
    elif len(numero_apartamento) > 10:
        errores.append(f'Fila {numero_fila}: numero_apartamento admite máximo 10 caracteres.')

    piso = _leer_entero(fila.get('piso'))
    if piso is None or not 1 <= piso <= MAX_PISOS:
        errores.append(f'Fila {numero_fila}: piso debe ser un entero entre 1 y {MAX_PISOS}.')
    elif torre:
        piso_maximo = Apartamento.objects.filter(torre=torre).aggregate(
            maximo=Max('piso'),
        )['maximo'] or 1
        piso_maximo = min(piso_maximo, MAX_PISOS)
        if piso > piso_maximo:
            errores.append(
                f'Fila {numero_fila}: piso supera el máximo registrado para esta torre '
                f'({piso_maximo}).'
            )

    activo = _leer_booleano(fila.get('activo'), numero_fila, errores)
    if errores:
        return None, errores
    return {
        'torre': torre,
        'numero_apartamento': numero_apartamento,
        'piso': piso,
        'activo': activo,
    }, []


def _validar_nombre(value, columna, maximo, numero_fila, errores):
    nombre = unicodedata.normalize('NFC', _valor_texto(value))
    if len(nombre) < 2:
        errores.append(f'Fila {numero_fila}: {columna} debe tener al menos 2 letras.')
        return nombre
    if len(nombre) > maximo:
        errores.append(f'Fila {numero_fila}: {columna} admite máximo {maximo} caracteres.')
        return nombre
    try:
        validar_nombre_persona(nombre)
    except ValidationError:
        errores.append(
            f'Fila {numero_fila}: {columna} solo admite letras, espacios, guiones y apóstrofos.'
        )
    return nombre


def _leer_fecha(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    texto = _valor_texto(value)
    for formato in ('%Y-%m-%d', '%d/%m/%Y'):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    return None


def _leer_entero(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    texto = _valor_texto(value)
    return int(texto) if re.fullmatch(r'[0-9]+', texto) else None


def _leer_booleano(value, numero_fila, errores):
    if value is None or _valor_texto(value) == '':
        return None
    if isinstance(value, bool):
        return value
    texto = _valor_texto(value).casefold()
    if texto in ('1', 'si', 'sí', 'true', 'verdadero', 'activo'):
        return True
    if texto in ('0', 'no', 'false', 'falso', 'inactivo'):
        return False
    errores.append(
        f'Fila {numero_fila}: activo acepta Sí/No, 1/0 o Verdadero/Falso.'
    )
    return None


def _valor_texto(value):
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'Sí' if value else 'No'
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _normalizar_encabezado(value):
    texto = unicodedata.normalize('NFKD', _valor_texto(value))
    texto = ''.join(character for character in texto if not unicodedata.combining(character))
    return re.sub(r'[^a-z0-9]+', '_', texto.lower()).strip('_')


def _columna_canonica(header):
    for canonical, aliases in ALIAS_COLUMNAS.items():
        if header in aliases:
            return canonical
    return header


def _lanzar_errores_si_hay(errores):
    if not errores:
        return
    if len(errores) > MAX_ERRORES:
        errores = errores[:MAX_ERRORES]
        errores.append('Se omitieron errores adicionales; corrige las filas indicadas y vuelve a subir el archivo.')
    raise ErrorImportacion(errores)
