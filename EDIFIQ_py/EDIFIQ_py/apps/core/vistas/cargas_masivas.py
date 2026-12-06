import logging

from django.db import IntegrityError
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.core.formularios.cargas_masivas import ArchivoExcelForm
from apps.core.seguridad.acceso import login_required, resolve_schema_role
from apps.core.servicios.importaciones_masivas import (
    ErrorImportacion,
    MAX_FILAS,
    crear_plantilla,
    importar_apartamentos,
    importar_personas,
)
from apps.core.vistas.comunes import context

logger = logging.getLogger(__name__)


@login_required
@require_http_methods(['GET', 'POST'])
def carga_masiva_personas_view(request):
    return _carga_masiva_view(request, 'personas')


@login_required
@require_http_methods(['GET', 'POST'])
def carga_masiva_apartamentos_view(request):
    return _carga_masiva_view(request, 'apartamentos')


@login_required
def plantilla_personas_view(request):
    return _descargar_plantilla(request, 'personas')


@login_required
def plantilla_apartamentos_view(request):
    return _descargar_plantilla(request, 'apartamentos')


def _carga_masiva_view(request, tipo):
    if not _es_administrador(request):
        return HttpResponseForbidden('Solo el administrador puede cargar datos masivamente.')

    formulario = ArchivoExcelForm(
        request.POST or None,
        request.FILES or None,
    )
    errores = []
    resultado_items = []
    status = 200
    etiqueta = 'personas' if tipo == 'personas' else 'apartamentos'

    if request.method == 'POST':
        if formulario.is_valid():
            importer = importar_personas if tipo == 'personas' else importar_apartamentos
            try:
                resultado = importer(formulario.cleaned_data['archivo'])
            except ErrorImportacion as error:
                errores = error.errores
                status = 400
            except IntegrityError:
                logger.exception('Error de integridad durante la carga masiva de %s', tipo)
                errores = [
                    'La base de datos rechazó la importación. No se guardaron cambios; '
                    'revisa los duplicados y vuelve a intentar.'
                ]
                status = 400
            else:
                resultado_items = [
                    ('Filas importadas', resultado['filas']),
                ]
                if tipo == 'personas':
                    resultado_items.extend([
                        ('Personas creadas', resultado['personas_creadas']),
                        ('Personas actualizadas', resultado['personas_actualizadas']),
                        ('Asignaciones creadas', resultado['asignaciones_creadas']),
                        ('Asignaciones actualizadas', resultado['asignaciones_actualizadas']),
                    ])
                else:
                    resultado_items.extend([
                        ('Apartamentos creados', resultado['apartamentos_creados']),
                        ('Apartamentos actualizados', resultado['apartamentos_actualizados']),
                    ])
        else:
            status = 400

    columnas = (
        'tipo_documento, numero_documento, nombres, apellidos'
        if tipo == 'personas'
        else 'torre, numero_apartamento, piso'
    )
    return render(
        request,
        'carga_masiva.html',
        {
            **context(request),
            'form': formulario,
            'tipo': tipo,
            'etiqueta': etiqueta,
            'max_filas': MAX_FILAS,
            'columnas_requeridas': columnas,
            'plantilla_url': reverse(f'administrador:plantilla_{tipo}'),
            'modulo_url': reverse('administrador:module', kwargs={'slug': tipo}),
            'errores_importacion': errores,
            'resultado_items': resultado_items,
        },
        status=status,
    )


def _descargar_plantilla(request, tipo):
    if not _es_administrador(request):
        return HttpResponseForbidden('Solo el administrador puede descargar estas plantillas.')
    filename, content = crear_plantilla(tipo)
    response = HttpResponse(
        content,
        content_type=(
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        ),
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def _es_administrador(request):
    _rol, nombre, _slug = resolve_schema_role(request.user)
    return nombre == 'Administrador'
