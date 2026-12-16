from datetime import timedelta
from unittest.mock import patch
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .event_import import update_imported_event
from .mailing import queue_campaign, subscription_path
from .models import (
    AccountProfile, ApplicantCampaign, CampaignDelivery, EventWatch, FacultyEvent, QuizAttempt, QuizDirection, QuizQuestion,
)


User = get_user_model()
PASSWORD = 'Forest-Harbor_2880'


class ProfileTests(TestCase):
    def test_registration_validates_names_and_email_and_supports_email_login_and_reset(self):
        signup = reverse('account-register')
        data = {
            'username': 'new-applicant', 'first_name': 'Иван', 'last_name': 'Иванов', 'patronymic': 'Иванович',
            'email': 'New@EXAMPLE.com', 'role': 'applicant', 'password1': PASSWORD, 'password2': PASSWORD,
            'next': reverse('subscriptions'), 'is_staff': '1',
        }
        self.assertFormError(self.client.post(signup, {**data, 'first_name': '123'}).context['form'],
                             'first_name', 'В этом поле укажи имя буквами, как в документах.')
        self.assertRedirects(self.client.post(signup, data), reverse('subscriptions'))
        profile = AccountProfile.objects.get()
        self.assertEqual(profile.full_name, 'Иванов Иван Иванович')
        self.assertEqual(profile.email, 'new@example.com')
        self.assertFalse(profile.user.is_staff)
        self.client.logout()
        duplicate = self.client.post(signup, {**data, 'username': 'another'})
        self.assertIn('email', duplicate.context['form'].errors)
        self.assertRedirects(self.client.post(reverse('account-login'), {
            'username': 'NEW@example.com', 'password': PASSWORD, 'next': reverse('subscriptions'),
        }), reverse('subscriptions'))
        self.client.logout()
        self.assertRedirects(self.client.post(reverse('password_reset'), {'email': profile.email}), reverse('password_reset_done'))
        reset_url = next(line for line in mail.outbox[0].body.splitlines() if line.startswith('http'))
        reset = self.client.get(urlsplit(reset_url).path, follow=True)
        self.assertTrue(reset.context['validlink'])
        response = self.client.post(reset.redirect_chain[-1][0], {
            'new_password1': 'Hills-Cabin_7249', 'new_password2': 'Hills-Cabin_7249',
        })
        self.assertRedirects(response, reverse('password_reset_complete'))

    def test_existing_user_can_keep_username_and_fill_profile_afterwards(self):
        user = User.objects.create_user(username='old-user', password=PASSWORD)
        self.assertRedirects(self.client.post(reverse('account-login'), {'username': user.username, 'password': PASSWORD}),
                             reverse('account'))
        self.assertRedirects(self.client.post(reverse('account-profile'), {
            'first_name': 'Иван', 'last_name': 'Иванов', 'email': 'legacy@example.com', 'role': 'student',
        }), reverse('account-profile'))
        self.assertEqual(AccountProfile.objects.get(user=user).role, 'student')


class EventManagementTests(TestCase):
    def test_event_staff_create_publish_and_edit_without_access_to_user_accounts(self):
        editor = User.objects.create_user(username='event-editor', is_staff=True)
        editor.groups.add(Group.objects.get(name='Администраторы мероприятий'))
        self.client.force_login(editor)
        create = reverse('admin:content_facultyevent_add')
        today = timezone.localdate().isoformat()
        self.assertContains(self.client.get(create), 'Черновик')
        payload = {'title': 'День открытых дверей КТиИБ', 'start': today, 'status': 'draft',
                   'description': 'Презентация направлений.', 'kind': 'open_day', 'format': 'online', '_save': '1'}
        self.assertEqual(self.client.post(create, payload).status_code, 302)
        event = FacultyEvent.objects.get()
        self.assertEqual(event.start, event.end)
        self.assertIsNone(event.source_url)
        self.assertIsNone(event.checklist)
        self.assertEqual(self.client.get(reverse('admin:auth_user_changelist')).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin:content_applicantcampaign_changelist')).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin:content_facultyevent_delete', args=[event.pk])).status_code, 403)
        self.assertNotContains(self.client.get(reverse('events')), event.title)
        change = reverse('admin:content_facultyevent_change', args=[event.pk])
        self.assertEqual(self.client.post(change, {**payload, 'status': 'published', 'agenda': 'Знакомство с факультетом'}).status_code, 302)
        event.refresh_from_db()
        self.assertEqual(event.checklist['items'][0], 'Ссылка на встречу')
        self.assertContains(self.client.get(event.get_absolute_url()), 'Знакомство с факультетом')

    def test_editor_changes_survive_import_records_new_values_and_users_track_cancellation(self):
        today = timezone.localdate()
        source = 'https://rsue.ru/announcement'
        event = update_imported_event(source, title='Заголовок из анонса', start=today, end=today)
        editor = User.objects.create_user(username='organizer', is_staff=True)
        editor.groups.add(Group.objects.get(name='Администраторы мероприятий'))
        self.client.force_login(editor)
        payload = {'title': 'Заголовок редактора', 'start': today, 'end': today, 'status': 'published',
                   'source_url': source, 'description': 'Описание редактора', 'location': 'Аудитория 307', '_save': '1'}
        self.assertEqual(self.client.post(reverse('admin:content_facultyevent_change', args=[event.pk]), payload).status_code, 302)
        event = update_imported_event(source, title='Обновление источника', start=today, end=today, description='Из источника')
        self.assertTrue(event.protect_edits)
        self.assertEqual(event.import_snapshot['title'], 'Обновление источника')
        self.assertEqual(event.title, payload['title'])
        self.assertEqual(event.description, payload['description'])
        watcher = User.objects.create_user(username='watcher')
        self.client.force_login(watcher)
        watch = reverse('watch-event', args=[event.pk])
        for _ in range(2):
            self.assertRedirects(self.client.post(watch, {'action': 'follow'}), event.get_absolute_url())
        self.assertEqual(EventWatch.objects.filter(user=watcher).count(), 1)
        event.status = FacultyEvent.Status.CANCELLED
        event.save()
        self.assertNotContains(self.client.get(reverse('events')), event.title)
        self.assertContains(self.client.get(reverse('watched-events')), 'Отменено')
        self.assertContains(self.client.get(event.get_absolute_url()), 'Мероприятие отменено')
        self.assertRedirects(self.client.post(watch, {'action': 'unfollow', 'return_to': 'watched'}), reverse('watched-events'))
        self.assertFalse(EventWatch.objects.exists())

    def test_draft_event_is_hidden_from_public_endpoints(self):
        date = timezone.localdate() + timedelta(days=1)
        event = FacultyEvent.objects.create(title='Секретный черновик', start=date, end=date, status='draft')
        self.assertEqual(self.client.get(event.get_absolute_url()).status_code, 404)
        for route in ('events', 'home', 'search'):
            self.assertNotContains(self.client.get(reverse(route), {'q': 'черновик'}), event.title)


class MailingTests(TestCase):
    def test_confirmation_delivery_deduplication_and_unsubscribe(self):
        user = User.objects.create_user(username='subscriber')
        profile = AccountProfile.objects.create(user=user, email='applicant@example.com', role='applicant')
        User.objects.create_user(username='another')
        self.client.force_login(user)
        route = reverse('applicant-mail-preferences')
        self.client.post(route, {'action': 'subscribe'})
        self.client.post(route, {'action': 'subscribe'})
        self.assertEqual(len(mail.outbox), 1)
        profile.refresh_from_db()
        confirm = subscription_path(profile, 'confirm')
        self.client.logout()
        self.assertEqual(self.client.get(confirm).status_code, 200)
        profile.refresh_from_db()
        self.assertIsNone(profile.newsletter_confirmed_at)
        self.assertContains(self.client.post(confirm), 'Подписка подтверждена')
        campaign = ApplicantCampaign.objects.create(subject='День открытых дверей', body='Программа встречи')
        self.assertEqual(queue_campaign(campaign), 1)
        self.assertIsNone(queue_campaign(campaign))
        call_command('send_applicant_campaigns', verbosity=0)
        call_command('send_applicant_campaigns', verbosity=0)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[-1].to, [profile.email])
        self.assertIn(subscription_path(profile, 'unsubscribe'), mail.outbox[-1].body)
        next_campaign = ApplicantCampaign.objects.create(subject='Сроки приёма', body='Новое письмо')
        self.assertEqual(queue_campaign(next_campaign), 1)
        self.assertContains(self.client.post(subscription_path(profile, 'unsubscribe')), 'Подписка отключена')
        call_command('send_applicant_campaigns', verbosity=0)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(next_campaign.deliveries.get().status, CampaignDelivery.Status.SKIPPED)

    def test_admin_requires_confirmation_and_targets_only_opted_in_applicants(self):
        admin = User.objects.create_superuser(username='mail-editor')
        now = timezone.now()
        for name, role, confirmed in [('applicant', 'applicant', now), ('student', 'student', now), ('pending', 'applicant', None)]:
            AccountProfile.objects.create(user=User.objects.create_user(username=name), email=f'{name}@example.com',
                                          role=role, newsletter_confirmed_at=confirmed)
        campaign = ApplicantCampaign.objects.create(subject='День открытых дверей', body='Условия участия')
        self.client.force_login(admin)
        route = reverse('admin:content_applicantcampaign_changelist')
        payload = {'action': 'queue_selected', '_selected_action': [str(campaign.pk)]}
        self.assertContains(self.client.post(route, {**payload, 'index': '0'}), 'Подтверждённых подписчиков: 1')
        self.assertFalse(CampaignDelivery.objects.exists())
        self.assertEqual(self.client.post(route, {**payload, 'confirm_queue': 'yes'}).status_code, 302)
        self.assertEqual(CampaignDelivery.objects.get().email, 'applicant@example.com')


class QuizTests(TestCase):
    def test_staff_can_create_a_question_and_change_answer_weights_in_admin(self):
        self.client.force_login(User.objects.create_superuser(username='quiz-editor'))
        pi = QuizDirection.objects.get(code='pi')
        ist = QuizDirection.objects.get(code='ist')
        payload = {
            'text': 'Какой проект показать на дне открытых дверей?', 'required_for': pi.pk, 'is_active': 'on',
            'choices-TOTAL_FORMS': 2, 'choices-INITIAL_FORMS': 0, 'choices-MIN_NUM_FORMS': 0, 'choices-MAX_NUM_FORMS': 1000,
            'choices-0-text': 'Сервис для автоматизации заявок', 'choices-0-direction': pi.pk, 'choices-0-points': 3,
            'choices-1-text': 'Интеграцию с расписанием', 'choices-1-direction': ist.pk, 'choices-1-points': 2,
            '_save': '1',
        }
        self.assertEqual(self.client.post(reverse('admin:content_quizquestion_add'), payload).status_code, 302)
        question = QuizQuestion.objects.get(text=payload['text'])
        first, second = question.choices.order_by('pk')
        self.assertEqual(first.points, 3)
        url = reverse('admin:content_quizquestion_change', args=[question.pk])
        self.assertEqual(self.client.post(url, {
            **payload, 'choices-INITIAL_FORMS': 2, 'choices-0-id': first.pk, 'choices-1-id': second.pk,
            'choices-0-question': question.pk, 'choices-1-question': question.pk, 'choices-0-points': 6,
        }).status_code, 302)
        first.refresh_from_db()
        self.assertEqual(first.points, 6)

    def test_requires_login_and_includes_both_mandatory_blocks_and_persists_result(self):
        route = reverse('faculty-quiz')
        self.assertRedirects(self.client.get(route), f'/account/login/?next={route}')
        player = User.objects.create_user(username='player')
        self.client.force_login(player)
        entry = self.client.get(route)
        attempt = QuizAttempt.objects.get()
        self.assertEqual(len(attempt.questions), 7)
        selected = QuizQuestion.objects.filter(pk__in=[item['id'] for item in attempt.questions])
        self.assertEqual(set(selected.exclude(required_for=None).values_list('required_for__code', flat=True)), {'pi', 'ist'})
        url = reverse('faculty-quiz-attempt', args=[attempt.pk])
        self.assertRedirects(entry, url)
        self.assertRedirects(self.client.get(route), url)
        self.assertEqual(QuizAttempt.objects.count(), 1)
        self.assertNotContains(self.client.get(url), '"points"')
        answer = {f"question_{item['id']}": next(choice['id'] for choice in item['choices'] if choice['code'] == 'pi')
                  for item in attempt.questions}
        wrong = dict(answer)
        wrong[next(iter(wrong))] = 99999
        self.assertContains(self.client.post(url, wrong), 'Выбери один вариант')
        with patch('content.quiz.rng.choice', return_value='pi') as pick_result:
            self.assertRedirects(self.client.post(url, answer), url)
        pick_result.assert_called_once_with(('pi', 'ist'))
        attempt.refresh_from_db()
        self.assertEqual(attempt.result['title'], 'ПИ · Прикладная информатика')
        self.assertEqual(QuizDirection.objects.get(code='pri').title, 'ПРИ · Программная инженерия')
        self.assertContains(self.client.get(url), attempt.result['title'])
        QuizAttempt.objects.create(user=player, questions=attempt.questions)
        self.assertRedirects(self.client.get(route), url)
        self.assertNotContains(self.client.get(url), 'Пройти ещё раз')
        self.assertEqual(self.client.post(route).status_code, 405)
        other_player = User.objects.create_user(username='another-player')
        self.client.force_login(other_player)
        self.assertEqual(self.client.get(url).status_code, 404)

        other_attempt = QuizAttempt.objects.create(user=other_player, questions=attempt.questions)
        other_url = reverse('faculty-quiz-attempt', args=[other_attempt.pk])
        with patch('content.quiz.rng.choice', return_value='ist') as pick_result:
            self.assertRedirects(self.client.post(other_url, answer), other_url)
            self.assertRedirects(self.client.post(other_url, answer), other_url)
        pick_result.assert_called_once_with(('pi', 'ist'))
        other_attempt.refresh_from_db()
        self.assertEqual(other_attempt.result['title'], QuizDirection.objects.get(code='ist').title)
