import os
from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import escape


def generar_reporte_pdf(
    slug,
    title,
    model,
    objects,
    object_key,
    visit_status,
    filtros=(),
    total_registros=None,
):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.enums import TA_LEFT
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    buffer = BytesIO()
    page_size = landscape(A4)
    page_width, page_height = page_size
    pdf = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        leftMargin=30,
        rightMargin=30,
        topMargin=68,
        bottomMargin=42,
    )
    font = 'Helvetica'
    font_path = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    if not os.path.exists(font_path):
        font_path = r'C:\Windows\Fonts\arial.ttf'
    if os.path.exists(font_path):
        pdfmetrics.registerFont(TTFont('EdifiqUnicode', font_path))
        font = 'EdifiqUnicode'
    navy = colors.HexColor('#123d4a')
    blue = colors.HexColor('#1976d2')
    pale_blue = colors.HexColor('#eaf3fb')
    ink = colors.HexColor('#263746')
    muted = colors.HexColor('#667788')
    grid = colors.HexColor('#d9e2ec')
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'EdifiqReportTitle',
        parent=styles['Title'],
        fontName=font,
        fontSize=19,
        leading=24,
        textColor=navy,
        alignment=TA_LEFT,
        spaceAfter=3,
    )
    meta_style = ParagraphStyle(
        'EdifiqReportMeta',
        parent=styles['Normal'],
        fontName=font,
        fontSize=8,
        leading=11,
        textColor=muted,
    )
    section_style = ParagraphStyle(
        'EdifiqReportSection',
        parent=styles['Heading2'],
        fontName=font,
        fontSize=10,
        leading=13,
        textColor=navy,
        spaceBefore=5,
        spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        'EdifiqReportCell',
        parent=styles['Normal'],
        fontName=font,
        fontSize=7.5,
        leading=9.5,
        textColor=ink,
    )
    header_style = ParagraphStyle(
        'EdifiqReportHeader',
        parent=cell_style,
        fontName=font,
        fontSize=7,
        leading=8.5,
        textColor=colors.white,
    )
    filter_label_style = ParagraphStyle(
        'EdifiqReportFilterLabel',
        parent=cell_style,
        fontName=font,
        fontSize=8,
        textColor=navy,
    )
    filter_value_style = ParagraphStyle(
        'EdifiqReportFilterValue',
        parent=cell_style,
        fontSize=8,
    )
    generated_at = timezone.localtime().strftime('%d/%m/%Y %H:%M')
    total_registros = (
        len(objects) if total_registros is None else total_registros
    )
    filtros = list(filtros)

    def draw_page(canvas, document):
        canvas.saveState()
        canvas.setFillColor(navy)
        canvas.rect(0, page_height - 48, page_width, 48, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont(font, 17)
        canvas.drawString(30, page_height - 31, 'EDIFIQ')
        canvas.setFont(font, 8)
        canvas.drawRightString(
            page_width - 30,
            page_height - 29,
            'GESTIÓN RESIDENCIAL',
        )
        canvas.setStrokeColor(blue)
        canvas.setLineWidth(2)
        canvas.line(30, 30, page_width - 30, 30)
        canvas.setFillColor(muted)
        canvas.setFont(font, 7.5)
        canvas.drawString(30, 18, f'Reporte generado por EDIFIQ · {generated_at}')
        canvas.drawRightString(
            page_width - 30,
            18,
            f'Página {document.page}',
        )
        canvas.restoreState()

    story = [
        Paragraph(f'Reporte de {escape(str(title))}', title_style),
        Paragraph(
            f'Generado el {generated_at} · {total_registros:,} registro(s)',
            meta_style,
        ),
        Spacer(1, 10),
    ]
    if filtros:
        story.append(Paragraph('Filtros aplicados', section_style))
        filter_data = [
            [
                Paragraph(escape(str(label)), filter_label_style),
                Paragraph(escape(str(value)), filter_value_style),
            ]
            for label, value in filtros
        ]
        filter_table = Table(
            filter_data,
            colWidths=[145, page_width - pdf.leftMargin - pdf.rightMargin - 145],
            hAlign='LEFT',
        )
        filter_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), pale_blue),
            ('GRID', (0, 0), (-1, -1), .35, grid),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        story.extend([filter_table, Spacer(1, 10)])
    else:
        story.extend([
            Paragraph('Filtros aplicados', section_style),
            Paragraph('Sin filtros adicionales.', meta_style),
            Spacer(1, 10),
        ])

    fields = REPORTE_FIELDS.get(slug, [])
    headers = ['ID'] + [
        model._meta.get_field(field).verbose_name.title()
        for field in fields
    ]
    table_data = [
        [Paragraph(escape(str(header)), header_style) for header in headers]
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
                [Paragraph(escape(str(value)), cell_style) for value in row]
        )

    usable_width = page_width - pdf.leftMargin - pdf.rightMargin
    id_width = 42
    column_widths = [id_width] + [
        (usable_width - id_width) / max(len(fields), 1)
    ] * len(fields)
    table = Table(
        table_data,
        colWidths=column_widths,
        repeatRows=1,
        hAlign='LEFT',
    )
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), navy),
        ('GRID', (0, 0), (-1, -1), .35, grid),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        (
            'ROWBACKGROUNDS',
            (0, 1),
            (-1, -1),
            [colors.white, colors.HexColor('#f4f7fa')],
        ),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(table)
    if total_registros > len(objects):
        story.extend([
            Spacer(1, 8),
            Paragraph(
                f'Se muestran los primeros {len(objects):,} registros de '
                f'{total_registros:,} encontrados.',
                meta_style,
            ),
        ])
    pdf.build(story, onFirstPage=draw_page, onLaterPages=draw_page)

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
