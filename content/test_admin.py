from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.admin.models import DELETION, LogEntry
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import AssistantQuestion, FacultyEvent, FeedbackMessage, NewsPost, QuizAttempt, SiteSuggestion


class FacultyAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.admin = users.create_superuser(username='admin-test')
        cls.editor = users.create_user(username='editor-test', is_staff=True)
        cls.editor.user_permissions.add(Permission.objects.get(codename='view_newspost'))
        NewsPost.objects.create(title='Тестовый черновик')
        FeedbackMessage.objects.create(name='Студент', email='student@example.com', subject='Вопрос', message='Текст')
        SiteSuggestion.objects.create(user=cls.editor, title='Новое предложение', description='Текст')
        SiteSuggestion.objects.create(user=cls.editor, title='Принятое предложение', description='Текст',
                                      status=SiteSuggestion.Status.RESOLVED)
        today = timezone.localdate()
        cls.upcoming = FacultyEvent.objects.create(
            title='Семинар', start=today, end=today, source_url='https://example.com/upcoming', is_scientific=True,
        )
        yesterday = today - timedelta(days=1)
        FacultyEvent.objects.create(title='Прошедшее событие', start=yesterday, end=yesterday, source_url='https://example.com/past')

    def test_dashboard_links_to_the_filtered_lists(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('admin:index'))
        self.assertTemplateUsed(response, 'admin/faculty_index.html')
        metrics = {row['label']: row for row in response.context['faculty_metrics']}
        self.assertEqual({name: row['count'] for name, row in metrics.items()}, {
            'Новые обращения': 1, 'Новые предложения': 1, 'Черновики новостей': 1, 'Предстоящие события': 1,
        })
        self.assertContains(response, 'aria-label="Новые обращения: 1"')
        self.assertContains(response, 'aria-label="Новые предложения: 1"')
        suggestions = self.client.get(metrics['Новые предложения']['url'])
        self.assertContains(suggestions, 'Новое предложение')
        self.assertNotContains(suggestions, 'Принятое предложение')
        events = self.client.get(metrics['Предстоящие события']['url'])
        self.assertEqual(list(events.context['cl'].result_list), [self.upcoming])
        drafts = self.client.get(metrics['Черновики новостей']['url'])
        self.assertContains(drafts, 'Тестовый черновик')

    def test_dashboard_shows_only_authorized_models(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse('admin:index'))
        self.assertContains(response, reverse('admin:content_newspost_changelist'))
        self.assertNotContains(response, reverse('admin:content_newspost_add'))
        self.assertNotContains(response, 'Новые обращения')
        self.assertNotContains(response, 'Новые предложения')
        self.assertNotContains(response, 'Предстоящие события')
        self.assertEqual(self.client.get(reverse('admin:content_feedbackmessage_changelist')).status_code, 403)

    def test_only_administrator_can_grant_and_revoke_editor_access(self):
        users = get_user_model().objects
        member = users.create_user(username='new-member')
        users_url = reverse('admin:auth_user_changelist')
        group = Group.objects.get(name='Редакторы сайта')
        self.editor.user_permissions.add(Permission.objects.get(codename='change_user'))
        self.client.force_login(self.editor)
        self.assertEqual(self.client.post(users_url, {'action': 'grant_editor', '_selected_action': member.pk}).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin:content_assistantquestion_changelist')).status_code, 403)
        self.assertFalse(users.get(pk=member.pk).is_staff)
        self.assertFalse(group.user_set.filter(pk=member.pk).exists())

        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(users_url, {'action': 'grant_editor', '_selected_action': member.pk}), users_url)
        editor = users.get(pk=member.pk)
        self.assertTrue(editor.is_staff)
        self.assertTrue(editor.has_perm('content.change_program'))
        self.assertFalse(editor.has_perm('auth.change_user'))
        self.assertRedirects(self.client.post(users_url, {'action': 'revoke_editor', '_selected_action': member.pk}), users_url)
        self.assertFalse(users.get(pk=member.pk).is_staff)
        self.assertFalse(group.user_set.filter(pk=member.pk).exists())

    def test_assistant_suggestions_show_unanswered_questions_and_keywords(self):
        AssistantQuestion.objects.create(question='где шахматы', topic='fact-0', count=5, unanswered_count=3)
        AssistantQuestion.objects.create(question='можно ли шахматы', topic='fact-1', count=2, unanswered_count=2)
        AssistantQuestion.objects.create(question='где расписание', topic='schedule', count=10)
        self.client.force_login(self.admin)
        url = reverse('admin:content_assistantquestion_changelist')
        response = self.client.get(url)
        self.assertContains(response, 'Что добавить в ответы помощника')
        self.assertEqual(response.context['suggested_questions'], [('где шахматы', 3), ('можно ли шахматы', 2)])
        self.assertEqual(response.context['suggested_keywords'], [('шахматы', 5)])
        filtered = self.client.get(url, {'q': 'шахматы'})
        self.assertEqual(filtered.context['cl'].result_count, 2)

    def test_quiz_reset_confirms_scope_and_records_deletions(self):
        student = get_user_model().objects.create_user(username='student')
        QuizAttempt.objects.create(user=student, questions=[], completed_at=timezone.now(), result={'title': 'ПИ'})
        QuizAttempt.objects.create(user=student, questions=[])
        other_attempt = QuizAttempt.objects.create(user=self.editor, questions=[])
        url = reverse('admin:content_quizattempt_changelist')
        one = reverse('admin:content_quizattempt_reset_user', args=(student.pk,))
        all_results = reverse('admin:content_quizattempt_reset_all')

        self.client.force_login(self.editor)
        self.assertEqual(self.client.post(one).status_code, 403)
        self.editor.user_permissions.add(Permission.objects.get(codename='view_quizattempt'))
        self.assertNotContains(self.client.get(url), 'Сбросить у всех')
        self.assertEqual(self.client.post(all_results).status_code, 403)

        self.client.force_login(self.admin)
        results = self.client.get(url, {'q': 'student'})
        self.assertContains(results, one)
        self.assertContains(results, all_results)
        self.assertEqual(self.client.get(one).context['attempt_count'], 2)
        self.assertEqual(QuizAttempt.objects.count(), 3)
        self.assertRedirects(self.client.post(one), url)
        self.assertEqual(list(QuizAttempt.objects.all()), [other_attempt])
        self.assertEqual(self.client.get(all_results).context['attempt_count'], 1)
        self.assertRedirects(self.client.post(all_results), url)
        self.assertFalse(QuizAttempt.objects.exists())
        self.assertEqual(LogEntry.objects.filter(user=self.admin, action_flag=DELETION).count(), 3)

    def test_login_uses_faculty_branding(self):
        response = self.client.get(reverse('admin:login'))
        self.assertContains(response, 'Панель управления КТиИБ')
        self.assertContains(response, 'faculty/css/admin.css')
