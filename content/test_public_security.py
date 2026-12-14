from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Document, NewsPost, Program


@override_settings(DEBUG=False)
class PublicSecurityTests(TestCase):
    def test_not_found_shows_portrait_and_home_link_with_http_404(self):
        response = self.client.get('/missing-faculty-page/')

        self.assertContains(response, 'Атя тя тя!', status_code=404)
        self.assertContains(response, 'Евгений Николаевич Тищенко', status_code=404)
        self.assertContains(response, 'not-found-gesture.webp', status_code=404)
        self.assertContains(response, 'href="/">Вернуться на главную', status_code=404)

    def test_admin_routes_require_staff_for_anonymous_and_student(self):
        routes = [
            reverse('admin:index'),
            reverse('admin:auth_user_changelist'),
            reverse('admin:content_facultyevent_flyer', args=[1]),
        ]
        student = get_user_model().objects.create_user(username='ordinary-student')

        for user in (None, student):
            if user is not None:
                self.client.force_login(user)
            for route in routes:
                with self.subTest(user=user, route=route):
                    response = self.client.get(route)
                    self.assertRedirects(response, f'{reverse("admin:login")}?next={route}',
                                         fetch_redirect_response=False)

    def test_untrusted_markup_stays_text_and_non_web_links_are_hidden(self):
        post = NewsPost.objects.create(
            title='Заметка <demo-marker>',
            body='Текст <demo-marker>',
            source_url='file:///unpublished-material.txt',
            status=NewsPost.Status.PUBLISHED,
        )

        response = self.client.get(reverse('news_detail', args=[post.pk]))

        self.assertContains(response, '&lt;demo-marker&gt;')
        self.assertNotContains(response, '<demo-marker>')
        self.assertNotContains(response, 'unpublished-material.txt')
        program = Program(official_url='https://rsue.ru/sveden/education/')
        self.assertEqual(program.public_official_url, program.official_url)
        program.official_url = 'file:///unpublished-material.txt'
        self.assertEqual(program.public_official_url, '')

    def test_official_document_link_works_without_a_local_file(self):
        source = 'https://rsue.ru/sveden/document/'
        Document.objects.create(
            title='Сведения об образовательной организации', official_url=source,
            section=Document.Section.STUDENTS, is_published=True,
        )

        response = self.client.get(reverse('student-documents'))

        self.assertContains(response, f'href="{source}"')
