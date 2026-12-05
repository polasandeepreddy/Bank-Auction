"""Builds the downloadable auction sheet for one property."""
from io import BytesIO

from django.utils import timezone
from django.utils.html import escape
from PIL import Image as PILImage, ImageOps
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .templatetags.custom_filters import indian_currency, indian_currency_full

SITE_NAME = 'Bank Auctions'
SITE_EMAIL = 'bankauction.info@gmail.com'

ACCENT = colors.HexColor('#f4600f')
ACCENT_DARK = colors.HexColor('#c2470c')
TINT = colors.HexColor('#fff4ec')
INK = colors.HexColor('#1f2430')
MUTED = colors.HexColor('#6b7280')
LINE = colors.HexColor('#e7e5e4')

MARGIN = 16 * mm
PADDING = 6  # the page frame's own inner padding, in points
EDGE = MARGIN + PADDING
WIDTH = A4[0] - 2 * EDGE


def _style(name, **options):
    base = {'fontName': 'Helvetica', 'fontSize': 10, 'leading': 14, 'textColor': INK}
    base.update(options)
    return ParagraphStyle(name, **base)


TITLE = _style('title', fontName='Helvetica-Bold', fontSize=17, leading=22)
META = _style('meta', fontSize=9.5, textColor=MUTED)
HEADING = _style('heading', fontName='Helvetica-Bold', fontSize=11.5, leading=15, textColor=ACCENT_DARK,
                 spaceBefore=10, spaceAfter=3, keepWithNext=1)
LABEL = _style('label', fontSize=8.5, leading=11, textColor=MUTED)
VALUE = _style('value', fontName='Helvetica-Bold', fontSize=9.5, leading=13)
BODY = _style('body', fontSize=10, leading=15)
CARD_LABEL = _style('card-label', fontSize=8.5, leading=11, textColor=MUTED, alignment=TA_CENTER)
CARD_VALUE = _style('card-value', fontName='Helvetica-Bold', fontSize=15, leading=19, alignment=TA_CENTER)
CARD_MAIN = ParagraphStyle('card-main', parent=CARD_VALUE, textColor=ACCENT_DARK)
CARD_NOTE = _style('card-note', fontSize=8, leading=10, textColor=MUTED, alignment=TA_CENTER)


def _clean(value):
    # The built-in PDF fonts have no rupee sign; escaping keeps "<" and "&" from breaking the file.
    return escape(str(value).replace('₹', 'Rs. '))


def _text(value, style):
    return Paragraph(_clean(value), style)


def _money(amount):
    if amount is None:
        return 'NA'
    text = str(indian_currency_full(amount)).replace('₹', 'Rs.')
    paise = f'{amount:.2f}'.split('.')[1]
    return text if paise == '00' else f'{text}.{paise}'


def _short_money(amount):
    """'Rs. 5.20 Cr' under a large figure; nothing for amounts below one lakh."""
    if amount is None or amount < 100000:
        return ''
    return str(indian_currency(amount)).replace('₹', 'Rs.')


def _when(value):
    return timezone.localtime(value).strftime('%d %b %Y, %I:%M %p') if value else ''


def _photo(item):
    """The listing photo scaled to fit the page, or None if there is no readable file."""
    if not item.Image:
        return None
    try:
        with item.Image.open('rb') as handle:
            picture = ImageOps.exif_transpose(PILImage.open(handle)).convert('RGB')
        picture.thumbnail((1600, 1600))
    except Exception:  # a missing or damaged photo must not stop the download
        return None
    data = BytesIO()
    picture.save(data, 'JPEG', quality=85)
    data.seek(0)
    scale = min(WIDTH / picture.width, 58 * mm / picture.height)
    return Image(data, width=picture.width * scale, height=picture.height * scale)


def _cards(item):
    figures = [('RESERVE PRICE', item.Reserve_price, CARD_MAIN),
               ('EMD AMOUNT', item.EMD_amount, CARD_VALUE),
               ('BID INCREMENT', item.Bid_increment, CARD_VALUE)]
    row = [[Paragraph(label, CARD_LABEL), Spacer(1, 3), Paragraph(_money(amount), style),
            Paragraph(_short_money(amount) or '&nbsp;', CARD_NOTE)]
           for label, amount, style in figures]
    table = Table([row], colWidths=[WIDTH / 3] * 3)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), TINT),
        ('LINEABOVE', (0, 0), (-1, 0), 2, ACCENT),
        ('LINEAFTER', (0, 0), (1, 0), 3, colors.white),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 9),
    ]))
    return table


def _pairs(rows):
    """Label and value pairs laid out two to a line. Empty values are left out."""
    cells = [(_text(label, LABEL), _text(value, VALUE)) for label, value in rows if value]
    if len(cells) % 2:
        cells.append(('', ''))
    data = [[*cells[i], *cells[i + 1]] for i in range(0, len(cells), 2)]
    table = Table(data, colWidths=[WIDTH * part for part in (0.17, 0.33, 0.17, 0.33)])
    table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LINEBELOW', (0, 0), (-1, -1), 0.5, LINE),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    return table


def _decorate(canvas, doc):
    page_width, page_height = A4
    canvas.saveState()
    canvas.setFillColor(ACCENT)
    canvas.rect(0, page_height - 20 * mm, page_width, 20 * mm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica-Bold', 16)
    canvas.drawString(EDGE, page_height - 12.5 * mm, SITE_NAME)
    canvas.setFont('Helvetica', 9)
    canvas.drawRightString(page_width - EDGE, page_height - 12 * mm, SITE_EMAIL)
    canvas.setStrokeColor(LINE)
    canvas.line(EDGE, 17 * mm, page_width - EDGE, 17 * mm)
    canvas.setFillColor(MUTED)
    canvas.setFont('Helvetica', 7.5)
    canvas.drawString(EDGE, 12 * mm, 'Sold on an "as is where is" basis. Verify every detail with the bank before bidding.')
    canvas.drawString(EDGE, 8 * mm, f'Downloaded on {_when(timezone.now())}')
    canvas.drawRightString(page_width - EDGE, 8 * mm, f'Page {doc.page}')
    canvas.restoreState()


def build_property_pdf(item, output):
    doc = SimpleDocTemplate(output, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=28 * mm, bottomMargin=22 * mm,
                            title=f'Auction {item.Auction_id}', author=SITE_NAME)
    status = {'upcoming': 'Upcoming auction', 'live': 'Live auction', 'closed': 'Auction closed'}[item.status]
    place = ', '.join(part for part in (item.Location, item.City, item.State, item.Pin_code) if part)

    story = [
        _text(f'Auction ID {item.Auction_id}  |  {item.Property_Title}  |  {status}', META),
        Spacer(1, 3),
        _text(item.Title, TITLE),
        Spacer(1, 3),
        _text(place, META),
        Spacer(1, 10),
    ]
    photo = _photo(item)
    if photo:
        story += [photo, Spacer(1, 10)]
    story.append(_cards(item))

    inspection = ' to '.join(part for part in (_when(item.Inspection_start), _when(item.Inspection_end)) if part)
    story += [Paragraph('Important dates', HEADING), _pairs([
        ('EMD last date', _when(item.EMD_submission_date)),
        ('Inspection', inspection),
        ('Auction starts', _when(item.Auction_start_date)),
        ('Auction ends', _when(item.Auction_end_date)),
    ])]

    story += [Paragraph('Property details', HEADING), _pairs([
        ('Bank', item.Bank.Name),
        ('Branch', item.Bank.Branch),
        ('Category', str(item.Property_Title)),
        ('City', item.City),
        ('Location', item.Location),
        ('State', item.State),
        ('PIN code', item.Pin_code),
        ('Project', item.Project_name),
        ('Carpet area', item.Carpet_area),
        ('Built-up area', item.Built_up_area),
        ('Furnishing', item.get_Furnished_status_display()),
        ('Possession', item.get_Possession_type_display()),
        ('Action type', item.Action_type),
        ('Loan', 'Available' if item.Loan_available else ''),
    ])]

    # Last, so that a long description can run onto more pages.
    story.append(Paragraph('Description', HEADING))
    for line in (item.Description or 'NA').splitlines():
        story.append(_text(line, BODY) if line.strip() else Spacer(1, 8))

    doc.build(story, onFirstPage=_decorate, onLaterPages=_decorate)
