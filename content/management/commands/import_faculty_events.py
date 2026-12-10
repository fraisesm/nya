import re
from datetime import date, datetime, timedelta
from html import unescape
from urllib.parse import quote, urljoin, urlsplit

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.text import Truncator

from content.event_import import update_imported_event
from content.models import NewsPost

from .import_faculty_news import ARTICLE, MONTHS, RSUE, fetch


ANNOUNCEMENTS = '/universitet/novosti/anonsy.php'
CARD = re.compile(r'<div\s+id=["\']anonstext["\']>(.*?)</div>\s*<div\s+id=["\']anonsdata["\']>(.*?)</div>', re.S | re.I)
DETAIL = re.compile(r'<span class="news-date-time">.*?</span>\s*<h3>(.*?)</h3>(.*?)(?=<!--|</div>\s*</div>)', re.S | re.I)
OPEN_DAY = re.compile(r'открыт\w+\s+двер', re.I)
DATE_TEXT = re.compile(rf'\b(\d{{1,2}})\s+({"|".join(MONTHS)})(?:\s+(20\d{{2}}))?', re.I)
DATE_NUMBER = re.compile(r'\b\d{1,2}\.\d{1,2}\.20\d{2}\b')
TIME = re.compile(r'\b([01]?\d|2[0-3])[:.]([0-5]\d)\b(?!\.\d)')
EVENT = re.compile(r'конкурс|олимпиад|конференци|хакатон|семинар|выставк|форум', re.I)
SCIENCE_PATH = '/nauka/nauchnye-meropriyatiya/'
SCIENCE_KIND = re.compile(r'конференци|семинар|круглый стол|симпозиум|форум', re.I)
SCIENCE_REPORT = re.compile(r'конференци|научн\w+\s+семинар|круглый стол|симпозиум|день математика', re.I)
REPORT_LEAD = re.compile(r'^(?:\d|В\s+РГЭУ)', re.I)
REPORT_VERB = re.compile(r'\b(?:прош[её]л\w*|прошл[аио]|состоял\w+|отметили)\b', re.I)
SCIENCE_DATE = re.compile(
    rf'\b(?:(\d{{1,2}})\s*[-–—]\s*)?(\d{{1,2}})\s+({"|".join(MONTHS)})\s+(20\d{{2}})\b', re.I,
)


def parse_science_events(page):
    invitations = re.search(r'<h1>[^<]*приглашает вас принять участие[^<]*</h1>\s*<ul[^>]*>(.*?)</ul>', page, re.S | re.I)
    if not invitations:
        raise ValueError('Не найден раздел с приглашениями на научные мероприятия')
    for entry in re.findall(r'<li[^>]*>(.*?)</li>', invitations[1], re.S | re.I):
        body = re.split(r'<a\b', entry, maxsplit=1, flags=re.I)[0]
        text = plain(body)
        match = SCIENCE_DATE.search(text)
        link = re.search(r'href=["\']([^"\']+)["\']', entry, re.I)
        if not match or not link or not SCIENCE_KIND.search(text):
            continue
        url = urlsplit(urljoin(RSUE, unescape(link[1])))
        if url.scheme != 'https' or url.hostname not in ('www.rsue.ru', 'rsue.ru'):
            continue
        start, end, month, year = match.groups()
        try:
            month_number = MONTHS.index(month.lower()) + 1
            start_day = date(int(year), month_number, int(start or end))
            end_day = date(int(year), month_number, int(end))
        except ValueError:
            continue
        if start_day > end_day:
            continue
        source = url._replace(netloc='www.rsue.ru', path=quote(url.path, safe='/%')).geturl()
        yield text[:match.start()].rstrip(' ,—–;'), start_day, end_day, source


def plain(html):
    return ' '.join(unescape(strip_tags(html)).split())


def parse_report_date(title, body, published):
    lead = body.split('\n', 1)[0].split('. ', 1)[0]
    if not SCIENCE_REPORT.search(title) or not REPORT_LEAD.match(lead) or not REPORT_VERB.search(lead):
        return None
    match = DATE_TEXT.search(lead)
    if not match:
        return None
    number, month, year = match.groups()
    month_number = MONTHS.index(month.lower()) + 1
    inferred_year = published.year - int(published.month == 1 and month_number == 12)
    try:
        return date(int(year or inferred_year), month_number, int(number))
    except ValueError:
        return None


def parse_open_day(detail, publication):
    match = DETAIL.search(detail)
    if not match:
        return None
    title, content = map(plain, match.groups())
    # A dated title or a «Когда» block describes the event. Publication dates
    # and dates elsewhere in free-form text can instead be registration dates.
    when = re.search(r'(?:когда\s*:|состоится|пройдет|пройдёт).{0,100}', content, re.I)
    candidates = (title, when.group() if when else '', content[:180])
    for candidate in candidates:
        numeric = DATE_NUMBER.search(candidate)
        written = DATE_TEXT.search(candidate)
        try:
            if numeric:
                day = datetime.strptime(numeric.group(), '%d.%m.%Y').date()
                tail = candidate[numeric.end():]
            elif written:
                number, month, year = written.groups()
                inferred = publication.year + int(publication.month == 12 and month.lower() == 'января')
                day = date(int(year or inferred), MONTHS.index(month.lower()) + 1, int(number))
                tail = candidate[written.end():]
            else:
                continue
        except ValueError:
            continue
        time = TIME.search(tail[:55])
        return day, f'{int(time[1]):02d}:{time[2]}' if time else ''
    return None


class Command(BaseCommand):
    help = 'Обновляет афишу, дни открытых дверей и научные мероприятия РГЭУ.'

    def handle(self, *args, **options):
        today = timezone.localdate()
        cutoff = today - timedelta(days=6)
        reports = 0
        for post in NewsPost.objects.published().filter(
            source_url__startswith=RSUE + ARTICLE, published_at__date__gte=cutoff,
        ):
            published = timezone.localdate(post.published_at)
            event_date = parse_report_date(post.title, post.body, published)
            if event_date and cutoff <= event_date <= min(published, today):
                update_imported_event(post.source_url, title=post.title, start=event_date, end=event_date,
                                      is_scientific=True, description=post.body)
                reports += 1
        self.stdout.write(f'Обновлено прошедших научных событий из новостей: {reports}')
        try:
            cards = CARD.findall(fetch(RSUE + ANNOUNCEMENTS).decode('utf-8-sig'))
        except (OSError, ValueError) as error:
            raise CommandError(str(error)) from error
        if not cards:
            raise CommandError('Не найдены карточки анонсов РГЭУ')
        updated, unavailable = 0, []
        for html, dates in cards:
            link = re.search(r'href=["\'](/universitet/novosti/anonsy\.php\?ELEMENT_ID=\d+)["\']', html)
            if not link:
                continue
            title = plain(html)
            values = DATE_NUMBER.findall(dates)
            if not values:
                continue
            try:
                days = sorted(datetime.strptime(value, '%d.%m.%Y').date() for value in values)
            except ValueError:
                continue
            url = urljoin(RSUE, link[1])
            is_open_day = bool(OPEN_DAY.search(title))
            if not is_open_day and (len(days) != 2 or not EVENT.search(title) or days[-1] < cutoff):
                continue
            time = ''
            detail = ''
            try:
                detail = fetch(url).decode('utf-8-sig')
            except (OSError, ValueError) as error:
                unavailable.append(f'{url}: {error}')
            if is_open_day:
                if not detail:
                    continue
                parsed = parse_open_day(detail, days[0])
                if not parsed:
                    self.stderr.write(f'Дата дня открытых дверей не найдена: {url}')
                    continue
                day, time = parsed
                days = [day]
            if days[-1] < cutoff:
                continue
            fields = {
                'title': Truncator(title).chars(240), 'start': days[0], 'end': days[-1],
                'time': time, 'is_open_day': is_open_day, 'is_scientific': bool(SCIENCE_KIND.search(title)),
            }
            if match := DETAIL.search(detail):
                paragraphs = re.split(r'</p>|(?:<br\s*/?>\s*){2,}', match[2], flags=re.I)
                description = '\n\n'.join(filter(None, map(plain, paragraphs)))
                if description:
                    fields['description'] = description
            update_imported_event(url, **fields)
            updated += 1
        self.stdout.write(f'Обновлено общих анонсов: {updated}')
        try:
            science_page = fetch(RSUE + SCIENCE_PATH).decode('utf-8-sig')
            scientific = 0
            for title, start, end, source in parse_science_events(science_page):
                if end >= cutoff:
                    update_imported_event(source, title=Truncator(title).chars(240), start=start, end=end,
                                          is_scientific=True)
                    scientific += 1
            self.stdout.write(f'Обновлено научных мероприятий: {scientific}')
        except (OSError, ValueError) as error:
            unavailable.append(f'Научные мероприятия: {error}')
        if unavailable:
            raise CommandError('Часть анонсов недоступна: ' + '; '.join(unavailable))
