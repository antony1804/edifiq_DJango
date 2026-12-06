import os
from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import escape


def generar_reporte_pdf(slug, title, model, objects, object_key, visit_status):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    buffer = BytesIO()
    pdf = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=25,
        rightMargin=25,
        topMargin=32,
        bottomMargin=32,
    )
    styles = getSampleStyleSheet()
    font = 'Helvetica'
    font_path = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    if not os.path.exists(font_path):
        font_path = r'C:\Windows\Fonts\arial.ttf'
    if os.path.exists(font_path):
        pdfmetrics.registerFont(TTFont('EdifiqUnicode', font_path))
        font = 'EdifiqUnicode'
    styles['Normal'].fontName = font
    styles['Title'].fontName = font

    story = [
        Paragraph(f'EDIFIQ | Reporte de {escape(title)}', styles['Title']),
        Spacer(1, 10),
        Paragraph(
            'Generado: ' + timezone.localtime().strftime('%Y-%m-%d %H:%M'),
            styles['Normal'],
        ),
        Spacer(1, 14),
    ]
    fields = REPORTE_FIELDS.get(slug, [])
    headers = ['ID'] + [
        model._meta.get_field(field).verbose_name.title()
        for field in fields
    ]
    table_data = [
        [Paragraph(escape(str(header)), styles['Normal']) for header in headers]
    ]

    for obj in objects:
        row = [escape(object_key(model, obj))]
        for field in fields:
            value = getattr(obj, field, '')
            if value is None:
                value = ''
            if slug == 'visitas' and field == 'estado_visita':
                value = visit_status(obj)
            if isinstance(value, bool):
                value = 'Sí' if value else 'No'
            row.append(str(value)[:95])
        table_data.append(
            [Paragraph(escape(str(value)), styles['Normal']) for value in row]
        )

    page_width = landscape(A4)[0]
    column_widths = [50] + [
        (page_width - 100) / max(len(fields), 1)
    ] * len(fields)
    table = Table(
        table_data,
        colWidths=column_widths,
        repeatRows=1,
        hAlign='LEFT',
    )
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#d9e9e8')),
        ('GRID', (0, 0), (-1, -1), .35, colors.HexColor('#d4dce2')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        (
            'ROWBACKGROUNDS',
            (0, 1),
            (-1, -1),
            [colors.white, colors.HexColor('#f5f8fa')],
        ),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
        ('TOPPADDING', (0, 0), (-1, -1), 7),
    ]))
    story.append(table)
    pdf.build(story)

    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="edifiq_{slug}.pdf"'
    return response


REPORTE_FIELDS = {
    'personas': [
        'tipo_documento', 'numero_documento', 'nombres', 'apellidos',
        'telefono', 'correo',
    ],
    'residentes': [
        'persona', 'apartamento', 'tipo_residente', 'fecha_ingreso',
        'fecha_salida',
    ],
    'residentes_apartamentos': [
        'apartamento', 'persona', 'tipo_residente', 'fecha_ingreso',
        'fecha_salida',
    ],
    'torres': ['nombre_torre'],
    'apartamentos': ['torre', 'numero_apartamento', 'piso', 'activo'],
    'visitas': [
        'nombre_visitante', 'tipo_visita', 'tipo_documento',
        'documento_visitante', 'apartamento', 'motivo_visita',
        'fecha_ingreso', 'fecha_salida', 'estado_visita', 'autorizada',
    ],
    'paquetes': [
        'descripcion', 'remitente', 'apartamento', 'persona',
        'estado_paquete', 'fecha_recepcion', 'fecha_entrega',
    ],
    'reservas': [
        'zona', 'apartamento', 'fecha_reserva', 'hora_inicio', 'hora_fin',
        'cantidad_invitados', 'estado_reserva',
    ],
    'recibos': [
        'apartamento', 'tipo_servicio', 'periodo', 'fecha_emision',
        'estado_recibo', 'fecha_pago',
    ],
    'zonas': ['nombre', 'descripcion'],
    'usuarios': ['username', 'estado_usuario', 'persona', 'rol'],
}
