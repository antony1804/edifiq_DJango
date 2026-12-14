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
    generated_by='',
    generated_by_role='',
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
    navy = colors.HexColor('#111827')
    table_header = colors.HexColor('#1f2937')
    accent_blue = colors.HexColor('#2463eb')
    pale_blue = colors.HexColor('#f8faff')
    ink = colors.HexColor('#172033')
    muted = colors.HexColor('#667085')
    grid = colors.HexColor('#e2e8f0')
    author = generated_by.strip() or 'Usuario desconocido'
    if generated_by_role:
        author = f'{author} ({generated_by_role.strip()})'
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'EdifiqReportTitle',
        parent=styles['Title'],
        fontName=font,
        fontSize=19,
        leading=24,
        textColor=ink,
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
        textColor=ink,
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
        textColor=ink,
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
        canvas.setFillColor(accent_blue)
        canvas.rect(0, page_height - 50, page_width, 2, fill=1, stroke=0)
        canvas.setStrokeColor(accent_blue)
        canvas.setLineWidth(2)
        canvas.line(30, 30, page_width - 30, 30)
        canvas.setFillColor(muted)
        canvas.setFont(font, 7.5)
        canvas.drawString(
            30,
            18,
            f'Generado por {author} · {generated_at}',
        )
        canvas.drawRightString(
            page_width - 30,
            18,
            f'Página {document.page}',
        )
        canvas.restoreState()

    story = [
        Paragraph(f'Reporte de {escape(str(title))}', title_style),
        Paragraph(
            f'Generado el {generated_at} · Por {escape(author)} · '
            f'{total_registros:,} registro(s)',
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
    column_values = [[str(header)] for header in headers]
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
        for index, value in enumerate(row):
            column_values[index].append(str(value))
        table_data.append(
            [Paragraph(escape(str(value)), cell_style) for value in row]
        )

    usable_width = page_width - pdf.leftMargin - pdf.rightMargin
    column_widths = _calcular_anchos_columnas(
        column_values,
        usable_width,
    )
    table = Table(
        table_data,
        colWidths=column_widths,
        repeatRows=1,
        hAlign='LEFT',
    )
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), table_header),
        ('LINEBELOW', (0, 0), (-1, 0), 1, accent_blue),
        ('GRID', (0, 0), (-1, -1), .45, grid),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        (
            'ROWBACKGROUNDS',
            (0, 1),
            (-1, -1),
            [colors.white, colors.HexColor('#f1f5f9')],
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


def _calcular_anchos_columnas(column_values, usable_width):
    if not column_values:
        return []

    minimum_width = min(36, usable_width / len(column_values))
    maximum_width = max(minimum_width, usable_width * .4)
    preferred_widths = [
        max(
            minimum_width,
            min(
                maximum_width,
                12 + max(len(value) for value in values) * 4,
            ),
        )
        for values in column_values
    ]
    total_preferred_width = sum(preferred_widths)
    return [
        width * usable_width / total_preferred_width
        for width in preferred_widths
    ]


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
