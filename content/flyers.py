import re
from io import BytesIO
from urllib.parse import urlsplit

import qrcode
from PIL import Image, ImageDraw, ImageFont, ImageOps

from django.conf import settings
from django.utils.formats import date_format

from .event_checklists import EventKind
from .models import EventPartner


FORMATS = {'preview': (720, 900), 'png': (1080, 1350), 'pdf': (2480, 3508)}
PARTNER_LIMIT = 10
STYLE = {
    EventKind.OPEN_DAY: ('#0c3550', '#9fe0fd', 'door'),
    EventKind.CONFERENCE: ('#102b48', '#b6c9ff', 'podium'),
    EventKind.LECTURE: ('#143751', '#a8dbef', 'board'),
    EventKind.SEMINAR: ('#222f54', '#b7dcf7', 'discussion'),
    EventKind.WEBINAR: ('#1b3450', '#a8e4e0', 'screen'),
    EventKind.FORUM: ('#1e3654', '#f7cc9e', 'discussion'),
    EventKind.ROUND_TABLE: ('#19374b', '#a2d6cd', 'discussion'),
    EventKind.SYMPOSIUM: ('#293452', '#dbd0fd', 'podium'),
    EventKind.HACKATHON: ('#0c3945', '#a9ece0', 'code'),
    EventKind.WORKSHOP: ('#273a4d', '#ffe0a7', 'tools'),
    EventKind.PRACTICUM: ('#203951', '#c3e7ab', 'tools'),
    EventKind.OLYMPIAD: ('#173a51', '#ffd794', 'medal'),
    EventKind.DEFENSE: ('#25354a', '#ccd6ff', 'board'),
    EventKind.CULTURAL: ('#263353', '#ebbbef', 'spark'),
}


def draw_motif(draw, px, accent, motif):
    paths = {
        'door': (((653, 114), (653, 49), (702, 39), (702, 112), (653, 114)), ((713, 49), (741, 49), (741, 114))),
        'podium': (((656, 70), (741, 70), (728, 113), (669, 113), (656, 70)), ((681, 61), (689, 41), (712, 41))),
        'board': (((653, 47), (742, 47), (742, 100), (653, 100), (653, 47)), ((668, 81), (694, 64), (705, 76), (726, 57)), ((654, 109), (740, 109))),
        'discussion': (((688, 49), (737, 49), (737, 79), (726, 79), (715, 91), (715, 79), (688, 79), (688, 49)),
                       ((678, 64), (653, 64), (653, 97), (664, 97), (675, 109), (675, 97), (700, 97))),
        'screen': (((652, 48), (741, 48), (741, 98), (652, 98), (652, 48)), ((675, 111), (718, 111)), ((689, 61), (712, 73), (689, 85), (689, 61))),
        'code': (((671, 54), (652, 76), (671, 98)), ((722, 54), (743, 76), (722, 98)), ((714, 45), (681, 108))),
        'tools': (((657, 100), (716, 42), (738, 64), (680, 122)), ((674, 58), (719, 103)), ((681, 51), (668, 64))),
        'medal': (((673, 44), (677, 78), (697, 89), (721, 77), (726, 44)), ((655, 50), (669, 50), (673, 65), (664, 73)), ((726, 50), (741, 50), (736, 69), (722, 75)), ((698, 89), (698, 111)), ((678, 111), (717, 111))),
        'spark': (((699, 40), (710, 68), (741, 76), (710, 86), (699, 113), (687, 86), (654, 76), (688, 67), (699, 40)),),
    }
    for line in paths[motif]:
        draw.line([(px(x), px(y)) for x, y in line], fill=accent, width=px(3), joint='curve')


def partner_words(value):
    return ' ' + ' '.join(re.findall(r'[^\W_]+', value.casefold().replace('ё', 'е'))) + ' '


def flyer_partners(event):
    selected = list(event.partners.all()[:PARTNER_LIMIT])
    if not event.detect_partners or len(selected) >= PARTNER_LIMIT:
        return selected
    fields = tuple(map(partner_words, (event.title, event.description, event.organizer)))
    catalogue = EventPartner.objects.filter(auto_detect=True).exclude(pk__in=[partner.pk for partner in selected])
    for partner in catalogue.iterator():
        terms = map(partner_words, (partner.name, *partner.keywords.splitlines()))
        if any(len(term.strip()) >= 3 and any(term in field for field in fields) for term in terms):
            selected.append(partner)
            if len(selected) == PARTNER_LIMIT:
                break
    return selected


def draw_frog(draw, px, x, y):
    green, shade = '#a8c4c7', '#799ba0'
    draw.ellipse(tuple(map(px, (x, y + 4, x + 24, y + 17))), fill=green)
    for eye in (x + 2, x + 15):
        draw.ellipse(tuple(map(px, (eye, y, eye + 7, y + 7))), fill=green)
        draw.ellipse(tuple(map(px, (eye + 3, y + 2, eye + 4, y + 4))), fill=shade)
    draw.arc(tuple(map(px, (x + 7, y + 7, x + 17, y + 13))), 10, 170, fill=shade, width=max(1, px(1)))


def public_event_url(request, event):
    path = event.get_absolute_url()
    origin = settings.FACULTY_PUBLIC_URL.strip().rstrip('/')
    try:
        parts = urlsplit(origin)
        local = parts.hostname in ('localhost', '127.0.0.1', '::1')
        port = parts.port
    except ValueError:
        return ''
    if settings.DEBUG and local:
        return request.build_absolute_uri(path)
    if (parts.scheme != 'https' or not parts.hostname or local or parts.username or parts.password
            or parts.path or parts.query or parts.fragment or port == 0 or len(origin) > 230):
        return ''
    return origin + path


def wrap_text(text, font, max_width):
    lines = []
    line = ''
    for word in text.split():
        combined = f'{line} {word}' if line else word
        if font.getlength(combined) <= max_width:
            line = combined
            continue
        if line:
            lines.append(line)
        line = word
        while font.getlength(line) > max_width:
            end = 1
            while font.getlength(line[:end + 1]) <= max_width:
                end += 1
            lines.append(line[:end])
            line = line[end:]
    if line:
        lines.append(line)
    return '\n'.join(lines)


def render_flyer(event, output, public_url=''):
    width, height = FORMATS[output]
    scale = width / 800
    surface = Image.new('RGB', (width, height), '#f1f7fc')
    draw = ImageDraw.Draw(surface)
    base = settings.BASE_DIR / 'static' / 'faculty'
    kind = event.event_kind
    ink, accent, motif = STYLE.get(kind, ('#10374b', '#bce4db', None))
    white = '#ffffff'
    design_height = height / scale
    partners = flyer_partners(event)

    def px(value):
        return round(value * scale)

    def box(coords, fill, radius=0):
        draw.rounded_rectangle(tuple(map(px, coords)), radius=px(radius), fill=fill)

    def font(size, bold=False):
        result = ImageFont.truetype(base / 'fonts' / 'InterVariable.ttf', px(size))
        if bold:
            axes = result.get_variation_axes()
            result.set_variation_by_axes([700 if axis['name'] == b'Weight' else axis['default'] for axis in axes])
        return result

    def text(x, y, value, size, fill=ink, bold=False):
        draw.text((px(x), px(y)), value, fill=fill, font=font(size, bold), anchor='lt')

    def fit_text(x, y, value, max_width, max_height, size, fill=ink, bold=False, min_size=14):
        for candidate in range(size, min_size - 1, -1):
            face = font(candidate, bold)
            lines = wrap_text(value, face, px(max_width))
            spacing = px(candidate * .2)
            left, top, _, bottom = draw.multiline_textbbox((0, 0), lines, font=face, spacing=spacing)
            if bottom - top <= px(max_height):
                draw.multiline_text((px(x) - left, px(y) - top), lines, fill=fill, font=face, spacing=spacing)
                return (bottom - top) / scale
        raise ValueError('Текст не помещается в макет. Сократи название или место проведения.')

    box((0, 0, 800, 610 if partners else 660), ink)
    box((40, 43, 117, 101), white, 11)
    with Image.open(base / 'images' / 'logo.webp') as source:
        logo = ImageOps.contain(source.convert('RGBA'), (px(64), px(47)))
    surface.paste(logo, (px(78) - logo.width // 2, px(72) - logo.height // 2), logo)
    box((127, 43, 204, 101), white, 11)
    with Image.open(base / 'images' / 'rsue-emblem.png') as source:
        emblem = ImageOps.contain(source.convert('RGBA'), (px(56), px(48)))
    surface.paste(emblem, (px(165) - emblem.width // 2, px(72) - emblem.height // 2), emblem)
    text(219, 51, 'КТиИБ', 23, white, True)
    text(219, 80, 'РГЭУ (РИНХ)', 14, accent)
    if motif:
        draw_motif(draw, px, accent, motif)
    if kind != EventKind.OTHER:
        text(44, 140, kind.label.upper(), 17, accent, True)
    fit_text(42, 181 if kind != EventKind.OTHER else 143, event.title, 716, 251 if partners else 299, 66, white, True)

    when = date_format(event.start, 'j E Y')
    if event.end != event.start:
        when += ' — ' + date_format(event.end, 'j E Y')
    if event.time:
        when += f' · {event.time} мск'
    venue = ' · '.join(filter(None, (event.get_format_display(), event.location)))
    date_top = 461 if partners else 512
    box((40, date_top, 760, date_top + (169 if partners else 211)), white, 20)
    text(62, date_top + 19, 'ДАТА И МЕСТО' if venue else 'ДАТА', 15, ink, True)
    fit_text(62, date_top + 48, when, 676, 39, 28, ink, True)
    if venue:
        fit_text(62, date_top + 94, venue, 676, 60 if partners else 75, 24)

    if partners:
        text(44, 644, 'СООРГАНИЗАТОРЫ И ПАРТНЁРЫ', 14, ink, True)
        columns = min(5, len(partners))
        cell = 720 / columns
        for index, partner in enumerate(partners):
            x, y = 40 + index % columns * cell, 666 + index // columns * 49
            box((x, y, x + cell - 6, y + 43), white, 7)
            if partner.logo:
                try:
                    with partner.logo.open('rb') as file, Image.open(file) as source:
                        if source.width * source.height > 4_000_000:
                            raise ValueError('Большой логотип')
                        mark = ImageOps.contain(source.convert('RGBA'), (px(cell - 20), px(33)))
                    surface.paste(mark, (px(x + (cell - 6) / 2) - mark.width // 2, px(y + 22) - mark.height // 2), mark)
                    continue
                except (OSError, ValueError, Image.DecompressionBombError):
                    pass
            fit_text(x + 7, y + 5, partner.name, cell - 20, 34, 14, ink, True, min_size=8)

    footer = design_height - 224
    box((40, footer, 760, design_height - 40), '#dcebf5', 20)
    if public_url:
        qr = qrcode.QRCode(border=4)
        qr.add_data(public_url)
        qr.make()
        qr.box_size = max(1, px(139) // (qr.modules_count + 2 * qr.border))
        image = qr.make_image().get_image().convert('RGB')
        surface.paste(image, (px(65), px(footer + 92) - image.height // 2))
        text(229, footer + 49, 'О событии', 30, ink, True)
        fit_text(229, footer + 96, 'Открой карточку мероприятия по QR-коду', 494, 68, 21)
    else:
        text(62, footer + 49, event.get_status_display() if event.status != event.Status.PUBLISHED else 'Предпросмотр', 28, ink, True)
        note = ('QR-код доступен для опубликованного события.' if event.status != event.Status.PUBLISHED
                else 'Для QR-кода нужен публичный адрес сайта.')
        text(62, footer + 97, note, 19)
    draw_frog(draw, px, 676 + 21 * ((event.pk or 0) % 3), design_height - 64)

    buffer = BytesIO()
    if output == 'pdf':
        surface.save(buffer, format='PDF', resolution=300, quality=95, title=f'Афиша · {event.title}')
    else:
        surface.save(buffer, format='PNG', compress_level=3)
    return buffer.getvalue()
