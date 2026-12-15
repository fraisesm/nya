from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from content.models import (
    AdmissionPlan, FacultyProject, FacultyUpdate, NewsCategory, NewsPost,
    Program, ProjectApplication, SiteSuggestion, Subscription, UpdateTopic,
)
from content.updates import record_update

from .load_faculty_materials import load_catalog


PROJECTS = (
    (
        'Демо · Карта аудиторий факультета',
        FacultyProject.Kind.DEVELOPMENT,
        'Собираем карту третьего этажа с номерами аудиторий и подсказками для посетителей. '
        'Первая версия показывает маршрут от лестницы до деканата и учебных кабинетов.',
        'Нужны участники для вёрстки схемы и проверки маршрутов.',
    ),
    (
        'Демо · Что ищут на сайте факультета',
        FacultyProject.Kind.RESEARCH,
        'Сравним способы навигации по учебным материалам на вымышленных примерах поисковых запросов. '
        'Результатом станет короткий отчёт с примерами формулировок и предложениями для каталога.',
        'Ищем участника для анализа запросов и подготовки отчёта.',
    ),
    (
        'Демо · Команда для студенческого хакатона',
        FacultyProject.Kind.TEAM,
        'Собираем команду для учебного хакатона. Для тренировки сделаем небольшой сервис, '
        'который помогает распределять задачи и готовить демонстрацию проекта.',
        'Ищем разработчика, дизайнера и участника для презентации.',
    ),
)

APPLICANT = 'demo-applicant'
PROJECT_OWNER = 'demo-project-owner'
DEMO_NEWS = 'Демо · Как работает лента подписок'


def demo_user(username):
    email = f'{username}@faculty-demo.invalid'
    user, created = get_user_model().objects.get_or_create(username=username, defaults={'email': email})
    if created:
        user.set_unusable_password()
        user.save(update_fields=['password'])
    elif user.email != email or user.is_staff or user.is_superuser:
        raise CommandError(f'Имя {username} уже занято другой учётной записью.')
    return user


def seed_subscriptions(user):
    recent = FacultyUpdate.objects.filter(
        news__status=NewsPost.Status.PUBLISHED,
    ).first()
    if recent is None:
        news = NewsPost.objects.published().first()
        if news is None:
            category, _ = NewsCategory.objects.get_or_create(name='Демо')
            news, _ = NewsPost.objects.get_or_create(
                category=category, title=DEMO_NEWS,
                defaults={
                    'body': 'Это пример новости для проверки личного кабинета. После подписки новые новости появляются в ленте.',
                    'status': NewsPost.Status.PUBLISHED,
                },
            )
        if news.status == NewsPost.Status.PUBLISHED:
            entry, created = record_update(UpdateTopic.NEWS, news, 'news', news._state.db)
            if created:
                FacultyUpdate.objects.filter(pk=entry.pk).update(created_at=news.published_at)

    earliest = FacultyUpdate.objects.order_by('created_at').values_list('created_at', flat=True).first()
    for topic in UpdateTopic.values:
        entry, created = Subscription.objects.get_or_create(user=user, topic=topic)
        if created and earliest:
            Subscription.objects.filter(pk=entry.pk).update(started_at=earliest - timedelta(seconds=1))


class Command(BaseCommand):
    help = 'Добавляет локальные демонстрационные данные для доски проектов и личного кабинета.'

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Демонстрационное наполнение доступно в режиме DEBUG.')

        owner = demo_user(PROJECT_OWNER)
        applicant = demo_user(APPLICANT)
        projects_added = 0
        for title, kind, description, looking_for in PROJECTS:
            project, created = FacultyProject.objects.get_or_create(
                owner=owner, title=title,
                defaults={'kind': kind, 'description': description, 'looking_for': looking_for},
            )
            projects_added += created
            ProjectApplication.objects.get_or_create(
                project=project, applicant=applicant,
                defaults={
                    'message': 'Хочу помочь с проектом. Могу уделять работе пару часов в неделю.',
                    'response': 'Спасибо за отклик. Начнём с обсуждения первой задачи.' if kind == FacultyProject.Kind.DEVELOPMENT else '',
                },
            )

        if not Program.objects.exists():
            load_catalog()
        plan, created = AdmissionPlan.objects.get_or_create(
            user=applicant,
            defaults={'completed': [AdmissionPlan.Step.PROGRAM], 'questions': 'Какие вступительные испытания нужны для выбранных направлений?'},
        )
        if created:
            plan.favorites.add(*Program.objects.filter(is_published=True, code__in=('09.03.04', '10.03.01')))

        for title, status, response in (
            ('Демо · Добавить карту в контакты', SiteSuggestion.Status.RESOLVED, 'Карта главного корпуса встроена в страницу контактов.'),
            ('Демо · Добавить подсказки к документам', SiteSuggestion.Status.REVIEW, ''),
            ('Демо · Добавить фильтр на доску проектов', SiteSuggestion.Status.NEW, ''),
        ):
            SiteSuggestion.objects.get_or_create(
                user=applicant, title=title,
                defaults={'description': 'Пример предложения для проверки статусов в личном кабинете.',
                          'status': status, 'response': response},
            )

        seed_subscriptions(applicant)
        self.stdout.write(self.style.SUCCESS(f'Демоданные готовы. Новых проектов: {projects_added}.'))
        self.stdout.write(f'Демо-аккаунты: {APPLICANT}, {PROJECT_OWNER}. Для входа задайте пароль через changepassword.')
