from html import unescape
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.text import Truncator

from .event_checklists import EventKind, attendance_checklist, classify_event


DOCUMENT_EXTENSIONS = ('pdf', 'docx', 'xlsx', 'pptx')
DOCUMENT_MAX_SIZE_MB = 10


def validate_document_size(file):
    if file.size > DOCUMENT_MAX_SIZE_MB * 1024 * 1024:
        raise ValidationError(
            f'Размер файла не должен превышать {DOCUMENT_MAX_SIZE_MB} МиБ.',
            code='document_too_large',
        )


class Department(models.Model):
    name = models.CharField('Название кафедры', max_length=200)
    description = models.TextField('Краткое описание', blank=True)
    display_order = models.PositiveIntegerField('Порядок отображения', default=0)
    is_published = models.BooleanField('Опубликовано', default=False)

    class Meta:
        verbose_name = 'Кафедра'
        verbose_name_plural = 'Кафедры'
        ordering = ('display_order', 'name', 'pk')

    def __str__(self):
        return self.name


class Program(models.Model):
    class EducationLevel(models.TextChoices):
        BACHELOR = 'bachelor', 'Бакалавриат'
        SPECIALIST = 'specialist', 'Специалитет'
        MASTER = 'master', 'Магистратура'
        POSTGRADUATE = 'postgraduate', 'Аспирантура'

    code = models.CharField('Код программы', max_length=20)
    title = models.CharField('Название программы', max_length=200)
    education_level = models.CharField(
        'Уровень образования', max_length=20, choices=EducationLevel.choices
    )
    description = models.TextField('Краткое описание', blank=True)
    department = models.ForeignKey(
        Department,
        verbose_name='Кафедра',
        related_name='programs',
        on_delete=models.PROTECT,
    )
    official_url = models.URLField('Ссылка на официальную страницу', blank=True)
    display_order = models.PositiveIntegerField('Порядок отображения', default=0)
    is_published = models.BooleanField('Опубликовано', default=False)

    class Meta:
        verbose_name = 'Направление подготовки'
        verbose_name_plural = 'Направления подготовки'
        ordering = ('display_order', 'title', 'pk')

    def __str__(self):
        return f'{self.code} — {self.title}'


class Document(models.Model):
    class Section(models.TextChoices):
        STUDENTS = 'students', 'Студентам'
        ADMISSIONS = 'admissions', 'Поступающим'

    title = models.CharField('Название документа', max_length=200)
    file = models.FileField(
        'Файл',
        upload_to='documents/%Y/%m/',
        max_length=255,
        validators=[
            FileExtensionValidator(allowed_extensions=DOCUMENT_EXTENSIONS),
            validate_document_size,
        ],
        help_text=(
            f'Форматы: {", ".join(DOCUMENT_EXTENSIONS).upper()}. '
            f'Максимальный размер: {DOCUMENT_MAX_SIZE_MB} МиБ.'
        ),
    )
    section = models.CharField('Раздел размещения', max_length=20, choices=Section.choices)
    display_order = models.PositiveIntegerField('Порядок отображения', default=0)
    is_published = models.BooleanField('Опубликовано', default=False)

    class Meta:
        verbose_name = 'Документ'
        verbose_name_plural = 'Документы'
        ordering = ('display_order', 'title', 'pk')

    def __str__(self):
        return self.title


class FeedbackMessage(models.Model):
    class Status(models.TextChoices):
        NEW = 'new', 'Новое'
        PROCESSED = 'processed', 'Обработано'

    name = models.CharField('Имя', max_length=100)
    email = models.EmailField('Email')
    subject = models.CharField('Тема', max_length=150)
    message = models.TextField('Сообщение', max_length=4000)
    created_at = models.DateTimeField('Дата отправки', auto_now_add=True)
    status = models.CharField('Статус', max_length=12, choices=Status.choices, default=Status.NEW)

    class Meta:
        verbose_name = 'Обращение'
        verbose_name_plural = 'Обращения'
        ordering = ('-created_at', '-pk')

    def __str__(self):
        return self.subject


class FacultyEvent(models.Model):
    title = models.CharField('Название', max_length=240)
    description = models.TextField('Описание', blank=True)
    location = models.CharField('Место проведения', max_length=240, blank=True)
    kind = models.CharField('Тип события', max_length=20, choices=EventKind.choices, blank=True)
    start = models.DateField('Дата начала')
    end = models.DateField('Дата окончания')
    time = models.CharField('Время', max_length=5, blank=True)
    source_url = models.URLField('Анонс РГЭУ', unique=True)
    is_open_day = models.BooleanField('День открытых дверей', default=False)
    is_scientific = models.BooleanField('Научное мероприятие', default=False)

    class Meta:
        ordering = ('end', 'start', 'pk')
        verbose_name = 'Событие'
        verbose_name_plural = 'События'

    @property
    def preview_title(self):
        prefix, opening_quote, quoted_title = self.title.partition('«')
        title, closing_quote, _ = quoted_title.rpartition('»')
        if self.is_scientific and prefix and opening_quote and closing_quote and title.strip():
            return title.strip()
        return self.title

    @property
    def checklist(self):
        return attendance_checklist(self)

    @property
    def event_kind(self):
        return classify_event(self)

    @property
    def is_past(self):
        return self.end < timezone.localdate()

    @property
    def official_source_url(self):
        try:
            source = urlsplit(self.source_url)
        except ValueError:
            return ''
        if source.scheme == 'https' and source.netloc.lower() in {'rsue.ru', 'www.rsue.ru'}:
            return self.source_url
        return ''

    def get_absolute_url(self):
        return reverse('event_detail', args=(self.pk,))

    def __str__(self):
        return self.title


class NewsCategory(models.Model):
    name = models.CharField('Название категории', max_length=80, unique=True)

    class Meta:
        verbose_name = 'Категория новости'
        verbose_name_plural = 'Категории новостей'
        ordering = ('name', 'pk')

    def __str__(self):
        return self.name


class NewsPostQuerySet(models.QuerySet):
    def published(self):
        return self.filter(status=NewsPost.Status.PUBLISHED)


class NewsPost(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Черновик'
        PUBLISHED = 'published', 'Опубликовано'

    title = models.CharField('Заголовок', max_length=200)
    summary = models.CharField(
        'Короткий анонс',
        max_length=300,
        blank=True,
        help_text='Если оставить поле пустым, сайт возьмёт начало полного текста.',
    )
    body = models.TextField('Текст')
    source_url = models.URLField('Первоисточник', max_length=400, unique=True, blank=True, null=True)
    photo = models.ImageField(
        'Фото',
        upload_to='news/%Y/%m/',
        max_length=255,
        blank=True,
        validators=[FileExtensionValidator(allowed_extensions=('jpg', 'jpeg', 'png', 'webp'))],
        help_text='Необязательно. Поддерживаются JPEG, PNG и WebP.',
    )
    photo_alt = models.CharField(
        'Описание фотографии',
        max_length=200,
        blank=True,
        help_text='Опишите, что видно на фотографии, если это важно для понимания новости.',
    )
    category = models.ForeignKey(
        NewsCategory,
        verbose_name='Категория',
        related_name='news_posts',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    published_at = models.DateTimeField('Дата публикации', default=timezone.now)
    status = models.CharField('Статус', max_length=12, choices=Status.choices, default=Status.DRAFT)

    objects = NewsPostQuerySet.as_manager()

    class Meta:
        verbose_name = 'Новость'
        verbose_name_plural = 'Новости'
        ordering = ('-published_at', '-pk')

    @property
    def display_summary(self):
        return self.summary.strip() or Truncator(unescape(strip_tags(self.body))).words(32)

    def __str__(self):
        return self.title


class FacultyProject(models.Model):
    class Kind(models.TextChoices):
        RESEARCH = 'research', 'Исследование'
        DEVELOPMENT = 'development', 'Разработка'
        TEAM = 'team', 'Поиск команды'

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='faculty_projects')
    title = models.CharField('Название', max_length=140)
    kind = models.CharField('Тип проекта', max_length=16, choices=Kind.choices)
    description = models.TextField('Описание', max_length=3000)
    looking_for = models.CharField('Кого ищете', max_length=200)
    is_open = models.BooleanField('Принимает отклики', default=True)
    created_at = models.DateTimeField('Опубликовано', auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-pk')
        verbose_name = 'Проект'
        verbose_name_plural = 'Проекты'

    def __str__(self):
        return self.title


class ProjectApplication(models.Model):
    project = models.ForeignKey(FacultyProject, on_delete=models.CASCADE, related_name='applications')
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='project_applications')
    message = models.TextField('О себе', max_length=2000)
    response = models.TextField('Ответ автора', max_length=2000, blank=True)
    created_at = models.DateTimeField('Отправлен', auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-pk')
        constraints = [models.UniqueConstraint(fields=('project', 'applicant'), name='unique_project_applicant')]


class AdmissionPlan(models.Model):
    class Step(models.TextChoices):
        PROGRAM = 'program', 'Выбрать направление'
        RULES = 'rules', 'Проверить правила и сроки приёма'
        ID = 'identity', 'Подготовить документ, удостоверяющий личность'
        EDUCATION = 'education', 'Подготовить документ об образовании'
        APPLICATION = 'application', 'Подать заявление'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='admission_plan')
    favorites = models.ManyToManyField(Program, blank=True, related_name='applicant_plans')
    completed = models.JSONField(default=list, blank=True)
    questions = models.TextField('Вопросы к приёмной комиссии', max_length=4000, blank=True)


class UpdateTopic(models.TextChoices):
    OPEN_DAYS = 'open-days', 'Дни открытых дверей'
    SCIENCE = 'science', 'Конференции и научные события'
    DOCUMENTS = 'documents', 'Новые документы'
    NEWS = 'news', 'Новости и объявления факультета'


class Subscription(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='faculty_subscriptions')
    topic = models.CharField(max_length=16, choices=UpdateTopic.choices)
    started_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('user', 'topic'), name='unique_subscription_topic')]


class FacultyUpdate(models.Model):
    topic = models.CharField(max_length=16, choices=UpdateTopic.choices)
    fingerprint = models.CharField(max_length=64, unique=True)
    title = models.CharField(max_length=240)
    event = models.ForeignKey(FacultyEvent, on_delete=models.CASCADE, null=True)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, null=True)
    news = models.ForeignKey(NewsPost, on_delete=models.CASCADE, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-pk')
        indexes = [models.Index(fields=('topic', 'created_at'))]


class SiteSuggestion(models.Model):
    class Status(models.TextChoices):
        NEW = 'new', 'Получено'
        REVIEW = 'review', 'В работе'
        RESOLVED = 'resolved', 'Решено'
        CLOSED = 'closed', 'Закрыто'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='site_suggestions')
    title = models.CharField('Тема', max_length=150)
    page = models.CharField('Страница', max_length=300, blank=True)
    description = models.TextField('Что улучшить', max_length=3000)
    status = models.CharField('Статус', max_length=12, choices=Status.choices, default=Status.NEW)
    response = models.TextField('Ответ редакции', max_length=3000, blank=True)
    created_at = models.DateTimeField('Отправлено', auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-pk')
        verbose_name = 'Предложение по сайту'
        verbose_name_plural = 'Предложения по сайту'

    def __str__(self):
        return self.title
