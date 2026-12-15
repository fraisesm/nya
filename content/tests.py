from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from faculty.resources import DEAN_OFFICE, OFFICIAL_LINKS

from .models import Department, Document, NewsCategory, NewsPost, Program


class SharedComponentsTests(TestCase):
    def test_header_search_uses_the_existing_search_route(self):
        department = Department.objects.create(name='Прикладная информатика', is_published=True)
        home = self.client.get(reverse('home'))
        self.assertContains(home, 'id="header-search" action="/search/" method="get"')
        self.assertContains(home, 'for="header-query"')
        self.assertContains(home, 'id="header-query" name="q"')

        results = self.client.get(reverse('search'), {'q': 'информатика'})
        self.assertContains(results, f'/about/#department-{department.pk}')
        self.assertContains(
            results,
            'id="header-query" name="q" type="search" maxlength="200" '
            'placeholder="Поиск по сайту" value="информатика"',
        )

    def test_catalogue_marks_both_the_parent_section_and_its_own_link(self):
        response = self.client.get(reverse('directions'))
        self.assertContains(response, 'href="/admissions/" aria-current="true"')
        self.assertContains(response, 'href="/directions/" aria-current="page"')
        self.assertContains(response, 'aria-controls="subnav-admissions"')

    def test_home_and_archive_render_the_same_news_card_content(self):
        post = NewsPost.objects.create(
            title='Заголовок новости',
            summary='Редакторская аннотация',
            body='Полный текст новости',
            photo='news/illustration.webp',
            status=NewsPost.Status.PUBLISHED,
        )
        for route, heading in (('home', 'h3'), ('news', 'h2')):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertTemplateUsed(response, 'includes/news_card.html')
                self.assertContains(response, f'<{heading} id="news-title-{post.pk}">{post.title}</{heading}>')
                self.assertContains(response, f'<p>{post.summary}</p>')
                self.assertNotContains(response, post.body)
                self.assertContains(response, 'class="news-card-image"')
                self.assertContains(response, reverse('news_detail', args=(post.pk,)))

    def test_news_without_a_photo_or_announcement_has_a_text_card(self):
        NewsPost.objects.create(
            title='Новость без изображения',
            summary='',
            body='<p>Текст для краткого анонса.</p>',
            status=NewsPost.Status.PUBLISHED,
        )
        response = self.client.get(reverse('news'))
        self.assertContains(response, 'news-card--text')
        self.assertContains(response, '<p>Текст для краткого анонса.</p>')
        self.assertNotContains(response, 'news-card-image')


class FacultyPagesTests(TestCase):
    def test_quick_links_point_to_sections_with_working_resources(self):
        home = self.client.get(reverse('home'))
        for route, anchor in (
            ('students', 'student-schedule'),
            ('admissions', 'admission-process'),
        ):
            with self.subTest(route=route, anchor=anchor):
                url = reverse(route)
                self.assertContains(home, f'href="{url}#{anchor}"')
                self.assertContains(self.client.get(url), f'id="{anchor}"')
        self.assertContains(self.client.get(reverse('students')), OFFICIAL_LINKS['schedule'])
        self.assertContains(home, f'href="{OFFICIAL_LINKS["schedule"]}"')
        self.assertContains(home, 'href="/events/"')
        self.assertContains(self.client.get(reverse('events')), OFFICIAL_LINKS['calendar'])
        self.assertNotContains(home, 'Новости пока не опубликованы.')
        for route in ('admission-documents', 'student-documents', 'history', 'departments', 'teachers', 'achievements'):
            with self.subTest(route=route):
                self.assertContains(home, f'href="{reverse(route)}"')
                self.assertEqual(self.client.get(reverse(route)).status_code, 200)
        self.assertContains(home, 'faculty/images/faculty-floor.jpg')
        self.assertNotContains(home, 'rsue-campus-1938.jpg')
        self.assertContains(self.client.get(reverse('history')), 'faculty/images/rsue-campus-1938.jpg')

    def test_catalogue_distinguishes_empty_catalogue_from_empty_search(self):
        route = reverse('directions')
        empty_catalogue = self.client.get(route)
        self.assertContains(empty_catalogue, OFFICIAL_LINKS['faculty_admissions'])
        self.assertNotContains(empty_catalogue, 'class="catalog-form"')

        department = Department.objects.create(name='Прикладная математика', is_published=True)
        program = Program.objects.create(
            department=department, title='Прикладная математика и информатика',
            code='01.03.02', education_level=Program.EducationLevel.BACHELOR, is_published=True,
        )
        populated_catalogue = self.client.get(route)
        self.assertContains(populated_catalogue, program.title)
        self.assertContains(populated_catalogue, 'class="catalog-form"')
        no_match = self.client.get(route, {'q': 'несуществующее направление'})
        self.assertContains(no_match, 'По выбранным условиям направления не найдены.')
        self.assertContains(no_match, 'class="catalog-form"')

    def test_a_published_document_remains_downloadable_in_its_section(self):
        document = Document.objects.create(
            title='Справка для студентов',
            file='documents/guide.pdf',
            section=Document.Section.STUDENTS,
            is_published=True,
        )
        students = self.client.get(reverse('students'))
        self.assertContains(students, f'id="document-{document.pk}"')
        self.assertContains(students, 'href="/media/documents/guide.pdf" download')
        self.assertNotContains(self.client.get(reverse('admissions')), document.title)

    def test_contacts_and_footer_share_the_same_public_phone(self):
        response = self.client.get(reverse('contacts'))
        self.assertContains(response, f'href="tel:{DEAN_OFFICE["phone_link"]}"', count=2)
        self.assertContains(response, 'id="feedback"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')


class PaginationLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = {}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'a' and attributes.get('rel') in ('prev', 'next'):
            self.links[attributes['rel']] = attributes['href']


class NewsArchiveTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = NewsCategory.objects.create(name='Конференции')
        cls.other_category = NewsCategory.objects.create(name='Олимпиады')
        cls.draft_category = NewsCategory.objects.create(name='Для черновиков')
        cls.posts = NewsPost.objects.bulk_create([
            NewsPost(
                title=f'Публикация {day}',
                summary='Редакторский анонс',
                body='Материал про конференцию',
                published_at=datetime(2025, 6, day, 9, tzinfo=timezone.utc),
                category=cls.category,
                status=NewsPost.Status.PUBLISHED,
            )
            for day in range(1, 16)
        ])
        cls.older_post = NewsPost.objects.create(
            title='Старый материал',
            summary='Про конференцию прошлого года',
            published_at=datetime(2024, 7, 1, tzinfo=timezone.utc),
            category=cls.category,
            status=NewsPost.Status.PUBLISHED,
        )
        NewsPost.objects.create(
            title='Другая категория',
            body='Материал про конференцию',
            published_at=datetime(2025, 6, 1, tzinfo=timezone.utc),
            category=cls.other_category,
            status=NewsPost.Status.PUBLISHED,
        )
        cls.uncategorized_post = NewsPost.objects.create(
            title='Ещё одна конференция',
            published_at=datetime(2025, 8, 1, tzinfo=timezone.utc),
            status=NewsPost.Status.PUBLISHED,
        )
        cls.draft = NewsPost.objects.create(
            title='Черновик про конференцию',
            published_at=datetime(2023, 5, 1, tzinfo=timezone.utc),
            category=cls.draft_category,
        )

    def test_search_filters_and_pagination_preserve_the_valid_parameters(self):
        route = reverse('news')
        query = {'q': 'КОНФЕРЕНЦИЮ', 'year': '2025', 'category': str(self.category.pk), 'sort': 'oldest'}
        first = self.client.get(route, {**query, 'unused': 'ignore'})
        self.assertEqual(list(first.context['news_posts']), self.posts[:12])
        first_links = PaginationLinks()
        first_links.feed(first.content.decode())
        next_query = parse_qs(urlsplit(first_links.links['next']).query)
        self.assertEqual(next_query, {key: [value] for key, value in {**query, 'page': '2'}.items()})

        second = self.client.get(route + first_links.links['next'])
        self.assertEqual(list(second.context['news_posts']), self.posts[12:])
        second_links = PaginationLinks()
        second_links.feed(second.content.decode())
        previous_query = parse_qs(urlsplit(second_links.links['prev']).query)
        self.assertEqual(previous_query, {**next_query, 'page': ['1']})

    def test_default_order_and_filter_choices_only_contain_published_content(self):
        response = self.client.get(reverse('news'))
        self.assertEqual(
            list(response.context['news_posts'])[:3],
            [self.uncategorized_post, self.posts[-1], self.posts[-2]],
        )
        self.assertNotContains(response, self.draft.title)
        self.assertNotContains(response, self.draft_category.name)
        self.assertNotContains(response, '<option value="2023">')
        self.assertEqual(self.client.get(reverse('news_detail', args=(self.draft.pk,))).status_code, 404)

    def test_home_shows_the_twelve_latest_published_posts(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(list(response.context['latest_news']), [self.uncategorized_post, *self.posts[:-12:-1]])

    def test_archive_search_in_title_and_summary(self):
        for query, post in (
            ('ЕЩЁ ОДНА КОНФЕРЕНЦИЯ', self.uncategorized_post),
            ('КОНФЕРЕНЦИЮ ПРОШЛОГО ГОДА', self.older_post),
        ):
            with self.subTest(query=query):
                response = self.client.get(reverse('news'), {'q': query})
                self.assertIn(post, response.context['news_posts'])

    def test_invalid_filters_return_field_errors_without_results(self):
        route = reverse('news')
        for field, value in (
            ('q', 'a' * 201),
            ('category', 'missing'),
            ('category', str(self.draft_category.pk)),
            ('year', '2023'),
            ('sort', 'unexpected'),
        ):
            with self.subTest(field=field, value=value[:24]):
                response = self.client.get(route, {field: value, 'page': '2'})
                self.assertContains(response, 'Проверьте указанные параметры')
                self.assertIn(field, response.context['filter_form'].errors)
                self.assertFalse(response.context['news_posts'])

    def test_empty_results_and_invalid_page(self):
        route = reverse('news')
        response = self.client.get(route, {'q': 'несуществующий запрос'})
        self.assertContains(response, 'По выбранным условиям новости не найдены.')
        self.assertContains(response, 'href="/news/">Сбросить')
        self.assertEqual(self.client.get(route, {'page': 'invalid'}).status_code, 404)

    def test_year_filter_uses_local_publication_time(self):
        post = NewsPost.objects.create(
            title='Публикация после полуночи по Москве',
            published_at=datetime(2025, 12, 31, 22, tzinfo=timezone.utc),
            status=NewsPost.Status.PUBLISHED,
        )
        response = self.client.get(reverse('news'), {'year': '2026'})
        self.assertEqual(list(response.context['news_posts']), [post])

    def test_article_shows_category_and_body_without_a_duplicate_intro(self):
        post = NewsPost.objects.create(
            title='Новость с фото',
            summary='   ',
            body='<p>Текст для аннотации &amp; детали.</p>',
            photo='news/illustration.webp',
            photo_alt='Преподаватель выступает перед студентами',
            category=self.category,
            status=NewsPost.Status.PUBLISHED,
        )
        detail = self.client.get(reverse('news_detail', args=(post.pk,)))
        self.assertContains(detail, f'href="/news/?category={self.category.pk}">{self.category.name}')
        self.assertNotContains(detail, 'class="news-summary"')
        self.assertContains(detail, 'Текст для аннотации', count=1)
        self.assertContains(detail, 'alt="Преподаватель выступает перед студентами"')
        self.assertContains(detail, 'К списку новостей')

    def test_rendered_cards_do_not_load_each_category_separately(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(reverse('news'))
        self.assertEqual(len(response.context['news_posts']), 12)
        separate_category_queries = [
            query for query in queries if 'FROM "content_newscategory"' in query['sql']
        ]
        self.assertEqual(len(separate_category_queries), 1)
