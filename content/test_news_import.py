import json
from io import BytesIO, StringIO
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from .models import NewsCategory, NewsPost


MODULE = 'content.management.commands.import_faculty_news'


def university_article(article_id, title, body):
    payload = json.dumps({'ID': str(article_id), 'NAME': title, 'DETAIL_TEXT': body})
    return f'<script>console.log({payload})</script><div id="date-news">4 декабря 2026</div>'.encode()


class NewsImportTests(TestCase):
    def test_rectors_telegram_imports_public_posts_only_once(self):
        published = timezone.now().isoformat()
        page = f'''<div data-post="rsue_rector/7">
          <div class="tgme_widget_message_text js-message_text">🎉 Студенты представили новые &amp; полезные проекты<br>Подробности</div>
          <time datetime="{published}"></time></div>
          <div data-post="rsue_rector/8"><time datetime="{published}"></time></div>'''.encode()
        with patch('content.management.commands.import_rectors_telegram.fetch', return_value=page):
            call_command('import_rectors_telegram', stdout=StringIO())
            post = NewsPost.objects.get(source_url='https://t.me/rsue_rector/7')
            self.assertEqual(post.title, 'Студенты представили новые & полезные проекты')
            post.title = 'Заголовок редактора'
            post.save(update_fields=['title'])
            call_command('import_rectors_telegram', stdout=StringIO())
        post.refresh_from_db()
        self.assertEqual(post.title, 'Заголовок редактора')
        self.assertEqual(NewsPost.objects.count(), 1)

    def test_telegram_backfill_saves_cover_and_replaces_source_category(self):
        published = timezone.now().isoformat()
        category = NewsCategory.objects.create(name='РГЭУ (РИНХ) · Telegram')
        post = NewsPost.objects.create(source_url='https://t.me/rsue_rinh/17', title='Лекция о цифровой безопасности',
                                       body='Редакторский текст', category=category)
        archive = f'''<div data-post="rsue_rinh/17">
          <a style="background-image:url('https://cdn4.telesco.pe/file/cover.jpg')"></a>
          <div class="tgme_widget_message_text">Лекция о цифровой безопасности</div>
          <time datetime="{published}"></time></div>'''.encode()
        feed = archive.replace(b'rsue_rinh/17', b'rsue_rector/27')
        picture = BytesIO()
        Image.new('RGB', (12, 12)).save(picture, format='JPEG')
        responses = {
            'https://t.me/s/rsue_rector': feed,
            'https://t.me/s/rsue_rinh?before=18': archive,
            'https://cdn4.telesco.pe/file/cover.jpg': picture.getvalue(),
        }
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            with patch('content.management.commands.import_rectors_telegram.fetch', side_effect=lambda url, **kw: responses[url]):
                call_command('import_rectors_telegram', backfill=True, stdout=StringIO())
            post.refresh_from_db()
            self.assertTrue(post.photo.name.endswith('.webp'))
            self.assertTrue(post.photo.storage.exists(post.photo.name))
        self.assertEqual(post.body, 'Редакторский текст')
        self.assertEqual(post.category.name, 'Наука и ИТ')

    def test_rsue_filters_article_text_and_preserves_existing_post(self):
        pages = {
            '1': university_article(1, 'Конференция', '<p>Студенты <b>КТиИБ</b> представили проекты.</p>'),
            '2': university_article(2, 'Другая конференция', '<script>КТиИБ</script><p>Юристы представили доклады.</p>'),
        }

        def fetch(url):
            return pages[url.rsplit('=', 1)[-1]]

        with patch(f'{MODULE}.fetch', side_effect=fetch):
            for _ in range(2):
                call_command('import_faculty_news', source='rsue', article_id=[1, 2], stdout=StringIO())
        post = NewsPost.objects.get()
        self.assertEqual(post.body, 'Студенты КТиИБ представили проекты.')
        self.assertEqual(post.status, NewsPost.Status.PUBLISHED)

    def test_vk_reads_multiple_pages_including_reposts_and_media_only_entries(self):
        pages = {
            '0': {'owner_id': -1, 'id': 42, 'date': 1796380000, 'copy_history': [{'text': 'Текст репоста'}]},
            '1': {'owner_id': -1, 'id': 43, 'date': 1796370000},
        }

        def fetch(url, *, data):
            query = parse_qs(data.decode())
            self.assertEqual(query['domain'], ['ktiib'])
            self.assertEqual(query['filter'], ['all'])
            return json.dumps({'response': {'count': 2, 'items': [pages[query['offset'][0]]]}})

        with patch.dict('os.environ', VK_ACCESS_TOKEN='test-token'), patch(f'{MODULE}.fetch', side_effect=fetch):
            for _ in range(2):
                call_command('import_faculty_news', source='vk', stdout=StringIO())
        self.assertEqual(NewsPost.objects.count(), 2)
        self.assertEqual(NewsPost.objects.get(source_url='https://vk.com/wall-1_42').body, 'Текст репоста')
