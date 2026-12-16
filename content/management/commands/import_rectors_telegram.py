import re
from datetime import datetime, timedelta
from html import unescape
from io import BytesIO
from urllib.parse import urlsplit

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.text import Truncator
from PIL import Image, ImageOps

from content.models import NewsCategory, NewsPost

from .import_faculty_news import fetch


CHANNEL = 'https://t.me/rsue_rector'
PUBLIC_FEED = 'https://t.me/s/rsue_rector'
MESSAGE = re.compile(r'<div class="tgme_widget_message_text\b[^>]*>(.*?)</div>', re.S)
TIMESTAMP = re.compile(r'<time\b[^>]*\bdatetime="([^"]+)"')
LINE_BREAK = re.compile(r'<br\s*/?>', re.I)
MEDIA = re.compile(r'''(?:background-image\s*:\s*url\(\s*|poster\s*=\s*)['"](https://[^'"\s]+)['"]''', re.I)
TELEGRAM_CDN = re.compile(r'cdn\d*\.(?:telesco\.pe|telegram-cdn\.org)')
LEGACY_CATEGORIES = ('Елена Макаренко · Telegram', 'РГЭУ (РИНХ) · Telegram', 'РГЭУ (РИНХ)', 'КТИиИБ ВКонтакте')
TOPICS = (
    ('Поступление', r'абитуриент|профориентац|день открыт\w+ двер|дни открыт\w+ двер|приёмн\w+ комисси|семейный профигид'),
    ('Наука и ИТ', r'хакатон|программирован|информационн\w+ безопас|цифров\w+ безопас|мошеннич|машинн\w+ обучен|математик|конференци|искусственн\w+ интеллект'),
    ('Учёба', r'диплом|учебн\w+ практик|учебн\w+ год|расписани|академическ'),
    ('Студенческая жизнь', r'квн|студенческ\w+ форум|твой ход|спорт|студсовет|преми[яию]|стипенди|работодател|недел\w+ карьеры'),
)


def topic_for(title):
    return next((topic for topic, pattern in TOPICS if re.search(pattern, title, re.I)), 'Университет')


def read_posts(html, channel='rsue_rector'):
    posts = re.findall(r'data-post="' + re.escape(channel) + r'/(\d+)"(.*?)(?=data-post="|\Z)', html, re.S)
    for post_id, block in posts:
        message = MESSAGE.search(block)
        stamp = TIMESTAMP.search(block)
        if not (message and stamp):
            continue
        try:
            published = datetime.fromisoformat(stamp[1])
        except ValueError:
            continue
        if timezone.is_naive(published):
            continue
        for line in LINE_BREAK.split(message[1]):
            clean = ' '.join(unescape(strip_tags(line)).split())
            clean = re.sub(r'^[^А-Яа-яЁёA-Za-z]+', '', clean)
            if len(clean) >= 24 and not clean.startswith(('https://', 'http://')):
                title = Truncator(Truncator(clean).words(18)).chars(180)
                yield post_id, published, title, tuple(dict.fromkeys(map(unescape, MEDIA.findall(block))))
                break


class Command(BaseCommand):
    help = 'Загружает свежие публикации из открытого Telegram-канала Елены Макаренко.'

    def add_arguments(self, parser):
        parser.add_argument('--backfill', action='store_true', help='Добавить обложки и темы уже опубликованным новостям из Telegram.')

    def save_cover(self, post, urls):
        if post.photo:
            return 0
        for url in urls[:5]:
            try:
                host = urlsplit(url).hostname or ''
                if not TELEGRAM_CDN.fullmatch(host):
                    continue
                data = fetch(url, limit=8 * 1024 * 1024)
                with Image.open(BytesIO(data), formats=('JPEG', 'PNG', 'WEBP')) as picture:
                    if picture.width * picture.height > 20_000_000:
                        continue
                    picture = ImageOps.exif_transpose(picture)
                    picture.thumbnail((1200, 900))
                    if picture.mode not in ('RGB', 'RGBA'):
                        picture = picture.convert('RGB')
                    encoded = BytesIO()
                    picture.save(encoded, format='WEBP', quality=82)
            except (OSError, ValueError, Image.DecompressionBombError):
                continue
            post.photo.save(f'telegram-{post.pk}.webp', ContentFile(encoded.getvalue()), save=False)
            post.save(update_fields=['photo'])
            return 1
        if urls:
            self.stderr.write(f'Обложка новости {post.pk} недоступна.')
        return 0

    def categorize(self, post):
        if post.category and post.category.name not in LEGACY_CATEGORIES:
            return
        post.category, _ = NewsCategory.objects.get_or_create(name=topic_for(post.title))
        post.save(update_fields=['category'])

    def backfill(self, seen):
        covers = 0
        for post in NewsPost.objects.filter(category__name__in=LEGACY_CATEGORIES).select_related('category'):
            self.categorize(post)
        posts = NewsPost.objects.filter(source_url__startswith='https://t.me/rsue_').select_related('category')
        for post in posts:
            self.categorize(post)
            if post.photo or post.source_url in seen:
                continue
            match = re.fullmatch(r'https://t.me/(rsue_rector|rsue_rinh)/(\d+)', post.source_url)
            if not match:
                continue
            channel, post_id = match.groups()
            try:
                html = fetch(f'https://t.me/s/{channel}?before={int(post_id) + 1}').decode('utf-8-sig')
            except (OSError, ValueError):
                self.stderr.write(f'Публикация {channel}/{post_id} недоступна.')
                continue
            matching_photos = next((urls for identifier, _, _, urls in read_posts(html, channel) if identifier == post_id), ())
            covers += self.save_cover(post, matching_photos)
        return covers

    def handle(self, *args, **options):
        try:
            posts = list(read_posts(fetch(PUBLIC_FEED).decode('utf-8-sig')))
        except (OSError, ValueError) as error:
            raise CommandError(f'Telegram Елены Макаренко: {error}') from error
        if not posts:
            raise CommandError('В публичной ленте Елены Макаренко не найдены текстовые публикации')
        changed = covers = 0
        seen = set()
        now = timezone.now()
        for post_id, published, title, urls in posts:
            if not now - timedelta(days=30) <= published <= now:
                continue
            source = f'{CHANNEL}/{post_id}'
            post, added = NewsPost.objects.get_or_create(source_url=source, defaults={
                'title': title,
                'body': 'Читать запись и посмотреть вложения можно в Telegram-канале Елены Макаренко.',
                'published_at': published,
                'status': NewsPost.Status.PUBLISHED,
            })
            self.categorize(post)
            covers += self.save_cover(post, urls)
            seen.add(source)
            changed += int(added)
        if options['backfill']:
            covers += self.backfill(seen)
        self.stdout.write(f'Новых публикаций из канала Елены Макаренко: {changed}. Добавлено обложек: {covers}.')
