from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import AdmissionPlan, FacultyProject, NewsPost, ProjectApplication, SiteSuggestion, Subscription


@override_settings(DEBUG=True)
class DemoSeedTests(TestCase):
    def seed(self):
        call_command('seed_demo', stdout=StringIO())

    def test_seed_is_repeatable_and_populates_the_private_demo(self):
        self.seed()
        applicant = get_user_model().objects.get(username='demo-applicant')
        self.assertFalse(applicant.has_usable_password())
        self.assertFalse(applicant.is_staff)
        project = FacultyProject.objects.first()
        project.description = 'Редактор уточнил описание'
        project.save()

        self.seed()
        project.refresh_from_db()
        self.assertEqual(project.description, 'Редактор уточнил описание')
        self.assertEqual(FacultyProject.objects.count(), 10)
        self.assertEqual(ProjectApplication.objects.count(), 10)
        self.assertEqual(SiteSuggestion.objects.count(), 10)
        self.assertEqual(Subscription.objects.filter(user=applicant).count(), 4)
        self.assertEqual(AdmissionPlan.objects.get(user=applicant).favorites.count(), 2)
        self.assertEqual(NewsPost.objects.published().count(), 1)

        self.client.force_login(applicant)
        self.assertContains(self.client.get(reverse('subscriptions')), 'Как работает лента подписок')
        self.assertContains(self.client.get(reverse('suggestions')), 'Карта главного корпуса встроена')

    def test_seed_refuses_to_use_an_unrelated_account(self):
        get_user_model().objects.create_user(username='demo-applicant', email='person@example.com')
        with self.assertRaises(CommandError):
            self.seed()
        self.assertFalse(FacultyProject.objects.exists())

    @override_settings(DEBUG=False)
    def test_published_site_requires_an_explicit_unprivileged_account(self):
        student = get_user_model().objects.create_user(username='student')
        with self.assertRaises(CommandError):
            self.seed()

        call_command('seed_demo', account=student.username, stdout=StringIO())
        self.assertEqual(SiteSuggestion.objects.filter(user=student).count(), 10)
        self.assertFalse(FacultyProject.objects.filter(title__startswith='Демо').exists())
        self.assertFalse(NewsPost.objects.published().exists())
