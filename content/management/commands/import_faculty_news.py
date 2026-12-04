import json
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from io import BytesIO
from os import environ
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils.html import strip_tags
from django.utils.timezone import localdate
from django.utils.text import Truncator
from PIL import Image

from content.models import NewsCategory, NewsPost


RSUE = 'https://www.rsue.ru'
ARCHIVE = '/universitet/novosti/'
ARTICLE = ARCHIVE + 'novosti.php?ELEMENT_ID='
VK_ENDPOINT = 'https://api.vk.com/method/wall.get'
MONTHS = 'января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split()
FACULTY = re.compile(
    r'\bф?кт\s*и?\s*иб\b|компьютерных\s+технологий\s+и\s+информационной\s+безопасности'
    r'|кафедр\w*\s+(?:информационной\s+безопасности|прикладной\s+математики\s+и\s+технологий\s+искусственного\s+интеллекта)',
    re.IGNORECASE,
)


def fetch(url, *, data=None, limit=4 * 1024 * 1024):
    # Windows curl uses the system networking stack, which also handles the
    # university host in environments where Python's TLS transport times out.
    curl = shutil.which('curl.exe')
    if url.startswith(f'{RSUE}/') and data is None and curl:
        try:
            result = subprocess.run(
                [curl, '--fail', '--silent', '--show-error', '--location', '--max-time', '12',
                 '--max-filesize', str(limit), '--user-agent', 'Mozilla/5.0', url],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=16, check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise OSError('Превышено время ожидания ответа РГЭУ') from error
        if result.returncode:
            raise OSError(result.stderr.decode(errors='replace').strip())
        return result.stdout
    request = Request(url, data=data, headers={'User-Agent': 'Mozilla/5.0 (compatible; FacultyNews/1.0)'})
    with urlopen(request, timeout=12) as response:
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError('Ответ превышает допустимый размер')
    return content


class ArticleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in {'script', 'style'}:
            self.hidden = True
        elif tag in {'p', 'div', 'br', 'li', 'blockquote', 'h2', 'h3'}:
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in {'script', 'style'}:
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def parse_rsue_article(page, article_id):
    for candidate in re.finditer(r'console\.log\(\s*(\{)', page):
        try:
            article, _ = json.JSONDecoder().raw_decode(page, candidate.start(1))
        except ValueError:
            continue
        if str(article.get('ID')) == str(article_id) and 'DETAIL_TEXT' in article:
            break
    else:
        raise ValueError('Страница не содержит данных статьи')

    title = ' '.join(strip_tags(article['NAME']).split())
    parser = ArticleText()
    parser.feed(article['DETAIL_TEXT'])
    body = '\n\n'.join(' '.join(line.split()) for line in ''.join(parser.parts).splitlines() if line.strip())
    if not FACULTY.search(f'{title}\n{body}'):
        return None

    published = re.search(r'id=["\']date-news["\'][^>]*>\s*(\d{1,2})\s+(\w+)\s+(\d{4})', page)
    if not published:
        raise ValueError('На странице не найдена дата новости')
    day, month, year = published.groups()
    date = datetime(int(year), MONTHS.index(month.lower()) + 1, int(day), tzinfo=timezone.utc)
    picture = article.get('DETAIL_PICTURE')
    photo_path = picture.get('SRC', '') if isinstance(picture, dict) else ''
    return title, body, date, urljoin(RSUE, photo_path) if photo_path.startswith('/upload/') else ''


def vk_post_text(post):
    parts = [post.get('text') or '']
    parts.extend(vk_post_text(item) for item in post.get('copy_history', []))
    return '\n\n'.join(part.strip() for part in parts if part.strip())


def vk_post_photo(post):
    for entry in [post, *post.get('copy_history', [])]:
        for attachment in entry.get('attachments', []):
            sizes = attachment.get('photo', {}).get('sizes', [])
            if sizes:
                return max(sizes, key=lambda size: size.get('width', 0)).get('url', '')
    return ''


class Command(BaseCommand):
    help = 'Загружает публичные новости РГЭУ и записи сообщества КТИиИБ ВКонтакте.'

    def add_arguments(self, parser):
        parser.add_argument('--source', choices=('rsue', 'vk', 'all'), default='all')
        parser.add_argument('--rsue-pages', type=int, default=2)
        parser.add_argument('--article-id', type=int, action='append', default=[])
        parser.add_argument('--days', type=int, help='Импортировать только публикации за указанное число календарных дней')
        parser.add_argument('--vk-pages', type=int, default=0, help='0 — весь доступный архив сообщества')

    def handle(self, *args, **options):
        if options['rsue_pages'] < 0 or options['vk_pages'] < 0:
            raise CommandError('Количество страниц должно быть неотрицательным')
        if options['days'] is not None and options['days'] < 1:
            raise CommandError('Число дней должно быть положительным')
        errors = []
        for source, importer in (('rsue', self.import_rsue), ('vk', self.import_vk)):
            if options['source'] not in (source, 'all'):
                continue
            try:
                importer(options)
            except (OSError, ValueError, CommandError) as error:
                errors.append(f'{source}: {error}')
        if errors:
            raise CommandError('\n'.join(errors))

    def save_post(self, category, source_url, title, body, published_at, photo_url=''):
        post, created = NewsPost.objects.get_or_create(
            source_url=source_url,
            defaults={
                'category': category, 'title': Truncator(title).chars(200), 'body': body,
                'published_at': published_at, 'status': NewsPost.Status.PUBLISHED,
            },
        )
        hostname = urlsplit(photo_url).hostname or ''
        if not post.photo and photo_url.startswith('https://') and (
            hostname == 'www.rsue.ru' or hostname.endswith(('.userapi.com', '.vk-cdn.net', '.vk.com'))
        ):
            try:
                data = fetch(photo_url, limit=8 * 1024 * 1024)
                with Image.open(BytesIO(data)) as picture:
                    suffix = {'JPEG': 'jpg', 'PNG': 'png', 'WEBP': 'webp'}.get(picture.format)
                    if suffix and picture.width * picture.height <= 20_000_000:
                        picture.verify()
                        post.photo.save(f'source-{post.pk}.{suffix}', ContentFile(data))
            except (OSError, ValueError, Image.DecompressionBombError):
                self.stderr.write(f'Фото пропущено для новости {post.pk}')
        return int(created)

    def import_rsue(self, options):
        cutoff = localdate() - timedelta(days=options['days'] - 1) if options['days'] else None
        ids = dict.fromkeys(str(number) for number in options['article_id'])
        if not ids:
            for page_number in range(1, options['rsue_pages'] + 1):
                page = fetch(f'{RSUE}{ARCHIVE}?PAGEN_2={page_number}').decode('utf-8-sig')
                listing = page.split('id="news-list"', 1)
                if len(listing) != 2:
                    raise ValueError('Изменилась разметка архива РГЭУ')
                ids.update(dict.fromkeys(re.findall(r'novosti\.php\?ELEMENT_ID=(\d+)', listing[1])))
        category, _ = NewsCategory.objects.get_or_create(name='РГЭУ (РИНХ)')
        existing = set(NewsPost.objects.exclude(photo='').filter(source_url__in=[f'{RSUE}{ARTICLE}{item}' for item in ids])
                       .values_list('source_url', flat=True))
        added = 0
        failures = []
        for article_id in ids:
            url = f'{RSUE}{ARTICLE}{article_id}'
            if url in existing:
                continue
            try:
                parsed = parse_rsue_article(fetch(url).decode('utf-8-sig'), article_id)
            except (OSError, ValueError) as error:
                failures.append(f'{article_id}: {error}')
                continue
            if parsed and (cutoff is None or parsed[2].date() >= cutoff):
                added += self.save_post(category, url, *parsed)
        self.stdout.write(f'РГЭУ: добавлено {added}, найдено ссылок {len(ids)}')
        if failures:
            raise CommandError(f'Часть статей недоступна ({len(failures)}). ' + '; '.join(failures[:3]))

    def import_vk(self, options):
        token = environ.get('VK_ACCESS_TOKEN', '').strip()
        if not token:
            raise CommandError('Для wall.get требуется VK_ACCESS_TOKEN')
        category, _ = NewsCategory.objects.get_or_create(name='КТИиИБ ВКонтакте')
        page_limit = options['vk_pages']
        cutoff = localdate() - timedelta(days=options['days'] - 1) if options['days'] else None
        added = offset = 0
        while not page_limit or offset < page_limit * 100:
            payload = urlencode({
                'domain': 'ktiib', 'filter': 'all', 'count': 100, 'offset': offset,
                'v': '5.199', 'access_token': token,
            }).encode()
            data = json.loads(fetch(VK_ENDPOINT, data=payload))
            if 'error' in data:
                raise CommandError(f'ВКонтакте вернул код ошибки {data["error"].get("error_code")}')
            response = data.get('response')
            if not isinstance(response, dict) or not isinstance(response.get('items'), list):
                raise ValueError('Неожиданный формат ответа wall.get')
            posts = response['items']
            for post in posts:
                date = datetime.fromtimestamp(post['date'], tz=timezone.utc)
                if cutoff is not None and localdate(date) < cutoff:
                    continue
                url = f'https://vk.com/wall{post["owner_id"]}_{post["id"]}'
                body = vk_post_text(post)
                title = body.splitlines()[0] if body else f'Запись КТИиИБ от {date:%d.%m.%Y}'
                added += self.save_post(
                    category, url, title, body or 'Вложения доступны в первоисточнике.', date, vk_post_photo(post),
                )
            offset += len(posts)
            if not posts or offset >= response['count']:
                break
            if cutoff is not None and any(not post.get('is_pinned') and localdate(datetime.fromtimestamp(
                post['date'], tz=timezone.utc,
            )) < cutoff for post in posts):
                break
        self.stdout.write(f'ВКонтакте: добавлено {added}, просмотрено {offset}')
