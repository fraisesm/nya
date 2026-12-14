import re
from datetime import datetime, timedelta
from html import unescape

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.text import Truncator

from content.models import NewsCategory, NewsPost

from .import_faculty_news import fetch


CHANNEL = 'https://t.me/rsue_rector'
PUBLIC_FEED = 'https://t.me/s/rsue_rector'
POST = re.compile(r'data-post="rsue_rector/(\d+)"(.*?)(?=data-post="|\Z)', re.S)
MESSAGE = re.compile(r'<div class="tgme_widget_message_text\b[^>]*>(.*?)</div>', re.S)
TIMESTAMP = re.compile(r'<time\b[^>]*\bdatetime="([^"]+)"')
LINE_BREAK = re.compile(r'<br\s*/?>', re.I)


def read_posts(html):
    for post_id, block in POST.findall(html):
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
                yield post_id, published, title
                break


class Command(BaseCommand):
    help = 'Загружает свежие публикации из открытого Telegram-канала Елены Макаренко.'

    def handle(self, *args, **options):
        try:
            posts = list(read_posts(fetch(PUBLIC_FEED).decode('utf-8-sig')))
        except (OSError, ValueError) as error:
            raise CommandError(f'Telegram Елены Макаренко: {error}') from error
        if not posts:
            raise CommandError('В публичной ленте Елены Макаренко не найдены текстовые публикации')
        category, _ = NewsCategory.objects.get_or_create(name='Елена Макаренко · Telegram')
        changed = 0
        now = timezone.now()
        for post_id, published, title in posts:
            if not now - timedelta(days=30) <= published <= now:
                continue
            _, added = NewsPost.objects.get_or_create(source_url=f'{CHANNEL}/{post_id}', defaults={
                'title': title,
                'body': 'Публикация из Telegram-канала Елены Макаренко. Подробности — в первоисточнике.',
                'category': category,
                'published_at': published,
                'status': NewsPost.Status.PUBLISHED,
            })
            changed += int(added)
        self.stdout.write(f'Новых публикаций из канала Елены Макаренко: {changed}.')
