from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    AdmissionPlan, Department, Document, FacultyEvent, FacultyProject, FacultyUpdate, NewsPost,
    Program, ProjectApplication, SiteSuggestion, UpdateTopic,
)


class AccountWorkflowsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user(username='researcher')
        cls.member = users.create_user(username='applicant')
        cls.stranger = users.create_user(username='reader')
        department = Department.objects.create(name='Кафедра', is_published=True)
        cls.program = Program.objects.create(
            title='Программная инженерия', code='09.03.04', education_level=Program.EducationLevel.BACHELOR,
            department=department, is_published=True,
        )

    def test_registration_signs_in_and_rejects_external_redirects(self):
        response = self.client.post(reverse('account-register'), {
            'username': 'new-member', 'password1': 'Forest-Harbor_2880', 'password2': 'Forest-Harbor_2880',
            'first_name': 'Алексей', 'last_name': 'Иванов', 'role': 'applicant', 'email': 'new-member@example.com',
            'next': 'https://example.com/',
        })
        self.assertRedirects(response, reverse('account'))
        self.assertFalse(get_user_model().objects.get(username='new-member').is_staff)
        self.assertRedirects(self.client.post(reverse('account-logout')), reverse('home'))
        self.assertRedirects(self.client.get(reverse('account')), '/account/login/?next=/account/')

    def test_registration_choices_are_limited_to_students_and_applicants(self):
        registration = reverse('account-register')
        form = self.client.get(registration).context['form']
        self.assertEqual(list(form.fields['role'].choices), [
            ('', 'Выбери'), ('applicant', 'Абитуриент'), ('student', 'Студент'),
        ])
        for role in ('other', 'editor'):
            response = self.client.post(registration, {
                'username': 'new-member', 'password1': 'Forest-Harbor_2880', 'password2': 'Forest-Harbor_2880',
                'first_name': 'Алексей', 'last_name': 'Иванов', 'role': role, 'email': 'new-member@example.com',
            })
            self.assertEqual(response.context['form'].errors.as_data()['role'][0].code, 'invalid_choice')
        self.assertFalse(get_user_model().objects.filter(username='new-member').exists())

    def test_project_workflow_and_private_replies(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse('new-faculty-project'), {
            'title': 'Прикладное исследование', 'description': 'Описание работы',
            'kind': FacultyProject.Kind.RESEARCH, 'looking_for': 'Участник',
        })
        project = FacultyProject.objects.get()
        self.assertRedirects(response, reverse('faculty-project', args=(project.pk,)))
        self.client.logout()
        self.assertContains(self.client.get(reverse('faculty-projects')), project.title)

        self.client.force_login(self.member)
        for _ in range(2):
            self.client.post(reverse('apply-faculty-project', args=(project.pk,)), {'message': 'Мой частный отклик'})
        application = ProjectApplication.objects.get()
        reply_url = reverse('reply-faculty-project', args=(application.pk,))

        self.client.force_login(self.stranger)
        project_url = reverse('faculty-project', args=(project.pk,))
        self.assertNotContains(self.client.get(project_url), 'Мой частный отклик')
        self.assertEqual(self.client.post(reply_url, {'response': 'Чужой ответ'}).status_code, 404)

        self.client.force_login(self.owner)
        self.assertContains(self.client.get(project_url), 'Мой частный отклик')
        self.assertRedirects(self.client.post(reply_url, {'response': 'Ответ автора проекта'}), project_url)
        self.client.post(reverse('close-faculty-project', args=(project.pk,)))
        self.client.force_login(self.member)
        self.assertContains(self.client.get(project_url), 'Ответ автора проекта')
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(project_url).status_code, 404)

    def test_favorites_checklist_and_questions_belong_to_current_user(self):
        self.client.force_login(self.member)
        favorite = reverse('favorite-program', args=(self.program.pk,))
        plan = reverse('admission-plan')
        for _ in range(2):
            self.assertRedirects(self.client.post(favorite, {'action': 'save'}), plan)
        self.assertRedirects(self.client.post(plan, {'completed': ['program'], 'questions': 'Уточнить испытания'}), plan)
        stored = AdmissionPlan.objects.get(user=self.member)
        self.assertEqual(stored.completed, ['program'])
        self.assertEqual(list(stored.favorites.all()), [self.program])
        self.assertContains(self.client.get(plan), self.program.title)
        self.client.force_login(self.stranger)
        self.assertNotContains(self.client.get(plan), 'Уточнить испытания')
        self.assertNotContains(self.client.get(plan), self.program.title)
        self.client.force_login(self.member)
        self.client.post(favorite, {'action': 'remove'})
        self.assertFalse(stored.favorites.exists())

    def test_subscriptions_deliver_only_selected_updates_and_ignore_repeated_imports(self):
        self.client.force_login(self.member)
        url = reverse('subscriptions')
        self.client.post(url, {'topics': [UpdateTopic.SCIENCE, UpdateTopic.DOCUMENTS, UpdateTopic.OPEN_DAYS]})
        today = timezone.localdate()
        event = FacultyEvent.objects.create(
            title='Новая конференция', start=today, end=today,
            source_url='https://example.com/conference', is_scientific=True,
        )
        event.save()
        Document.objects.create(
            title='Новые правила', file='documents/rules.pdf', is_published=True, section=Document.Section.ADMISSIONS,
        )
        NewsPost.objects.create(title='Новость без подписки', status=NewsPost.Status.PUBLISHED)
        response = self.client.get(url)
        self.assertContains(response, 'Новая конференция')
        self.assertContains(response, 'Новые правила')
        self.assertNotContains(response, 'Новость без подписки')
        self.assertEqual(FacultyUpdate.objects.filter(event=event).count(), 1)
        self.client.post(url, {'topics': [UpdateTopic.DOCUMENTS]})
        self.assertNotContains(self.client.get(url), 'Новая конференция')

    def test_suggestion_response_is_visible_only_to_owner(self):
        url = reverse('suggestions')
        self.client.force_login(self.member)
        self.assertRedirects(self.client.post(url, {
            'title': 'Проверить ссылку', 'page': '/students/', 'description': 'Проверьте ссылку из раздела',
        }), url)
        suggestion = SiteSuggestion.objects.get(user=self.member)
        editor = get_user_model().objects.create_superuser(username='site-editor')
        self.client.force_login(editor)
        admin_url = reverse('admin:content_sitesuggestion_change', args=(suggestion.pk,))
        self.client.post(admin_url, {'status': SiteSuggestion.Status.RESOLVED, 'response': 'Ссылка исправлена', '_save': '1'})
        self.client.force_login(self.member)
        self.assertContains(self.client.get(url), 'Ссылка исправлена')
        self.client.force_login(self.stranger)
        self.assertNotContains(self.client.get(url), 'Ссылка исправлена')
