from django.http import Http404
from django.shortcuts import get_object_or_404


def is_composite_model(model):
    return len(getattr(model._meta, 'pk_fields', [])) > 1


def object_key(model, obj):
    if is_composite_model(model):
        return '-'.join(str(getattr(obj, f.attname)) for f in model._meta.pk_fields)
    return str(obj.pk)


def get_object_by_key(model, key):
    if not is_composite_model(model):
        return get_object_or_404(model, pk=key)
    parts = str(key).split('-')
    fields = list(model._meta.pk_fields)
    if len(parts) != len(fields):
        raise Http404
    lookup = {}
    for field, part in zip(fields, parts):
        if not part.isdigit():
            raise Http404
        lookup[field.attname] = int(part)
    return get_object_or_404(model, **lookup)


def _estado_nombre(obj, field_name):
    rel = getattr(obj, field_name, None)
    return getattr(rel, 'nombre', '') if rel else ''


def visita_estado_display(visita):
    estado = _estado_nombre(visita, 'estado_visita')
    if estado in ('Finalizada', 'Cancelada'):
        return estado
    if visita.fecha_salida:
        return 'Finalizada'
    return 'Autorizada' if visita.autorizada or estado == 'Ingresó' else 'Pendiente por autorizar'
