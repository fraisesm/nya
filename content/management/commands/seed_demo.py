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
        'Карта аудиторий факультета',
        FacultyProject.Kind.DEVELOPMENT,
        'Собираем карту третьего этажа с номерами аудиторий и подсказками для посетителей. '
        'Первая версия показывает маршрут от лестницы до деканата и учебных кабинетов.',
        'Нужны участники для вёрстки схемы и проверки маршрутов.',
    ),
    (
        'Что ищут на сайте факультета',
        FacultyProject.Kind.RESEARCH,
        'Сравним способы навигации по учебным материалам на вымышленных примерах поисковых запросов. '
        'Результатом станет короткий отчёт с примерами формулировок и предложениями для каталога.',
        'Ищем участника для анализа запросов и подготовки отчёта.',
    ),
    (
        'Команда для студенческого хакатона',
        FacultyProject.Kind.TEAM,
        'Собираем команду для учебного хакатона. Для тренировки сделаем небольшой сервис, '
        'который помогает распределять задачи и готовить демонстрацию проекта.',
        'Ищем разработчика, дизайнера и участника для презентации.',
    ),
    (
        'Конструктор карточек для самопроверки', FacultyProject.Kind.DEVELOPMENT,
        'Учебный проект по созданию карточек с вопросами по алгоритмам. Пользователь выбирает тему и повторяет задания, на которые ещё не ответил.',
        'Нужны автор заданий и разработчик интерфейса.',
    ),
    (
        'Визуализация расписания нагрузки', FacultyProject.Kind.RESEARCH,
        'Сравним, как таблица и календарь помогают замечать свободные окна в расписании. Для исследования соберём искусственный набор занятий.',
        'Ищем участника для подготовки данных и диаграмм.',
    ),
    (
        'Каталог лабораторных работ', FacultyProject.Kind.DEVELOPMENT,
        'Учебный сервис хранит задания по темам и показывает, что нужно подготовить к следующей работе. В первой версии используем собственные упражнения.',
        'Нужны разработчик Django и участник для проверки сценариев.',
    ),
    (
        'Поиск по расписанию учебной группы', FacultyProject.Kind.DEVELOPMENT,
        'Проектируем прототип поиска по преподавателю, кабинету и времени занятия. Для проверки используем вымышленное расписание.',
        'Ищем участника со знаниями React и тестирования интерфейсов.',
    ),
    (
        'Изучаем доступность сайтов факультетов', FacultyProject.Kind.RESEARCH,
        'Проверим, как навигация работает с клавиатуры и при увеличении текста. Соберём наблюдения и подготовим рекомендации.',
        'Нужны участники для проверки страниц и составления отчёта.',
    ),
    (
        'Команда для сборки студенческого портфолио', FacultyProject.Kind.TEAM,
        'Собираем небольшой шаблон портфолио. В нём можно показать учебные проекты, роль в команде и ссылку на результат.',
        'Ищем дизайнера и автора текстов для шаблона.',
    ),
    (
        'Каталог наборов данных для практикумов', FacultyProject.Kind.RESEARCH,
        'Составим подборку открытых наборов по городу, транспорту и образованию. Проверим лицензии и опишем, для каких заданий подойдут данные.',
        'Нужен участник для проверки источников и подготовки метаданных.',
    ),
)

APPLICANT = 'demo-applicant'
PROJECT_OWNER = 'demo-project-owner'
EXAMPLE_NEWS = 'Как работает лента подписок'
OLD_PREFIX = 'Демо · '
SUGGESTIONS = (
    ('Добавить карту в контакты', '/contacts/', 'Показывать на карте вход в главный корпус.',
     SiteSuggestion.Status.RESOLVED, 'Карта главного корпуса встроена в страницу контактов.'),
    ('Добавить подсказки к документам', '/students/documents/', 'Кратко указать, для чего нужен каждый документ.',
     SiteSuggestion.Status.REVIEW, ''),
    ('Добавить фильтр на доску проектов', '/projects/', 'Дать возможность отдельно увидеть исследования, разработки и поиск команды.',
     SiteSuggestion.Status.NEW, ''),
    ('Показывать дату обновления документов', '/students/documents/', 'Добавить дату редакции рядом с названием документа.',
     SiteSuggestion.Status.NEW, ''),
    ('Уточнить маршрут до деканата', '/contacts/', 'Добавить ориентир после подъёма на третий этаж.',
     SiteSuggestion.Status.REVIEW, ''),
    ('Добавить ссылку на расписание в кабинет', '/account/', 'Вынести расписание в число быстрых переходов.',
     SiteSuggestion.Status.NEW, ''),
    ('Подписаться на события по типу', '/events/', 'Позволить выбрать дни открытых дверей или научные события.',
     SiteSuggestion.Status.RESOLVED, 'Эти темы можно выбрать в разделе подписок.'),
    ('Подсказать, где заказать справку', '/students/', 'Показать ссылку на МФЦ возле списка студенческих сервисов.',
     SiteSuggestion.Status.RESOLVED, 'Переход расположен в блоке «Справки и заявления».'),
    ('Добавить поиск по коду направления', '/directions/', 'Попробовать найти программу по её шифру.',
     SiteSuggestion.Status.RESOLVED, 'В каталоге работает поиск по коду и названию.'),
    ('Скрывать завершённые проекты по умолчанию', '/projects/', 'Отдельно показывать проекты, которые ещё принимают отклики.',
     SiteSuggestion.Status.NEW, ''),
)


def demo_user(username):
    email = f'{username}@faculty-demo.invalid'
    user, created = get_user_model().objects.get_or_create(username=username, defaults={'email': email})
    if created:
        user.set_unusable_password()
        user.save(update_fields=['password'])
    elif user.email != email or user.is_staff or user.is_superuser:
        raise CommandError(f'Имя {username} уже занято другой учётной записью.')
    return user


def seed_subscriptions(user, *, allow_example_news):
    recent = FacultyUpdate.objects.filter(
        news__status=NewsPost.Status.PUBLISHED,
    ).first()
    if recent is None:
        news = NewsPost.objects.published().first()
        if news is None and allow_example_news:
            category, _ = NewsCategory.objects.get_or_create(name='Подписки')
            news, _ = NewsPost.objects.get_or_create(
                category=category, title=EXAMPLE_NEWS,
                defaults={
                    'body': 'Это пример новости для проверки личного кабинета. После подписки новые новости появляются в ленте.',
                    'status': NewsPost.Status.PUBLISHED,
                },
            )
        if news is not None and news.status == NewsPost.Status.PUBLISHED:
            entry, created = record_update(UpdateTopic.NEWS, news, 'news', news._state.db)
            if created:
                FacultyUpdate.objects.filter(pk=entry.pk).update(created_at=news.published_at)

    earliest = FacultyUpdate.objects.order_by('created_at').values_list('created_at', flat=True).first()
    for topic in UpdateTopic.values:
        entry, created = Subscription.objects.get_or_create(user=user, topic=topic)
        if created and earliest:
            Subscription.objects.filter(pk=entry.pk).update(started_at=earliest - timedelta(seconds=1))


class Command(BaseCommand):
    help = 'Заполняет доску проектов и личный кабинет учебными примерами.'

    def add_arguments(self, parser):
        parser.add_argument('--account', help='Существующая непривилегированная учётная запись для примеров в кабинете.')

    @transaction.atomic
    def handle(self, *args, **options):
        account = options['account']
        if not settings.DEBUG and not account:
            raise CommandError('Укажи учётную запись для примеров через --account.')

        owner = demo_user(PROJECT_OWNER)
        if account:
            applicant = get_user_model().objects.filter(username=account, is_active=True, is_staff=False, is_superuser=False).first()
            if not applicant or applicant == owner:
                raise CommandError('Для примеров нужна отдельная активная учётная запись без прав персонала.')
        else:
            applicant = demo_user(APPLICANT)

        old_news = NewsPost.objects.filter(title=OLD_PREFIX + EXAMPLE_NEWS, source_url__isnull=True)
        old_news.update(title=EXAMPLE_NEWS, status=NewsPost.Status.DRAFT)
        if not NewsCategory.objects.filter(name='Подписки').exists():
            NewsCategory.objects.filter(name='Демо').update(name='Подписки')

        projects_added = 0
        for title, kind, description, looking_for in PROJECTS:
            if not FacultyProject.objects.filter(owner=owner, title=title).exists():
                FacultyProject.objects.filter(owner=owner, title=OLD_PREFIX + title).update(title=title)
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

        for title, page, description, status, response in SUGGESTIONS:
            SiteSuggestion.objects.filter(user__username=APPLICANT, title=OLD_PREFIX + title).update(title=title)
            SiteSuggestion.objects.get_or_create(
                user=applicant, title=title,
                defaults={'page': page, 'description': description, 'status': status, 'response': response},
            )

        seed_subscriptions(applicant, allow_example_news=settings.DEBUG and not account)
        self.stdout.write(self.style.SUCCESS(f'Наполнение готово. Новых проектов: {projects_added}.'))
