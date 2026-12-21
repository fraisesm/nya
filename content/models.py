import re
from html import unescape
from urllib.parse import urlsplit
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.text import Truncator

from .event_checklists import EventKind, attendance_checklist, classify_event


DOCUMENT_EXTENSIONS = ('pdf', 'docx', 'xlsx', 'pptx')
DOCUMENT_MAX_SIZE_MB = 10


def public_web_url(value):
    url = (value or '').strip()
    try:
        parsed = urlsplit(url)
        if parsed.scheme in {'http', 'https'} and parsed.hostname and not parsed.username and not parsed.password:
            return url
    except ValueError:
        pass
    return ''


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
    profiles = models.TextField('Профили', blank=True, help_text='По одному профилю на строку.')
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

    @property
    def public_official_url(self):
        return public_web_url(self.official_url)

    @property
    def profile_names(self):
        return [line.strip() for line in self.profiles.splitlines() if line.strip()]


class AssistantQuestion(models.Model):
    question = models.CharField('Вопрос', max_length=400, unique=True)
    topic = models.CharField('Последняя тема ответа', max_length=40)
    count = models.PositiveIntegerField('Число запросов', default=1)
    unanswered_count = models.PositiveIntegerField('Без ответа', default=0)
    last_asked = models.DateTimeField('Последний запрос', default=timezone.now)

    class Meta:
        verbose_name = 'Вопрос помощнику'
        verbose_name_plural = 'Популярные вопросы помощнику'
        ordering = ('-count', '-last_asked', 'pk')

    def __str__(self):
        return self.question


class Document(models.Model):
    class Section(models.TextChoices):
        STUDENTS = 'students', 'Студентам'
        ADMISSIONS = 'admissions', 'Поступающим'

    title = models.CharField('Название документа', max_length=200)
    file = models.FileField(
        'Файл',
        upload_to='documents/%Y/%m/',
        max_length=255,
        blank=True,
        validators=[
            FileExtensionValidator(allowed_extensions=DOCUMENT_EXTENSIONS),
            validate_document_size,
        ],
        help_text=(
            f'Форматы: {", ".join(DOCUMENT_EXTENSIONS).upper()}. '
            f'Максимальный размер: {DOCUMENT_MAX_SIZE_MB} МиБ.'
        ),
    )
    official_url = models.URLField('Официальная ссылка', max_length=500, blank=True)
    section = models.CharField('Раздел размещения', max_length=20, choices=Section.choices)
    display_order = models.PositiveIntegerField('Порядок отображения', default=0)
    is_published = models.BooleanField('Опубликовано', default=False)

    class Meta:
        verbose_name = 'Документ'
        verbose_name_plural = 'Документы'
        ordering = ('display_order', 'title', 'pk')

    def clean(self):
        super().clean()
        if self.official_url and not public_web_url(self.official_url):
            raise ValidationError({'official_url': 'Укажи ссылку с HTTP или HTTPS.'})
        if not self.file and not self.official_url:
            raise ValidationError('Загрузи файл или укажи официальную ссылку.')

    @property
    def resource_url(self):
        return self.file.url if self.file else public_web_url(self.official_url)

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


def validate_partner_logo_size(file):
    if file.size > 4 * 1024 * 1024:
        raise ValidationError('Размер логотипа не должен превышать 4 МиБ.')


class EventPartner(models.Model):
    name = models.CharField('Название', max_length=100, unique=True)
    keywords = models.TextField('Названия и сокращения для поиска', max_length=1000, blank=True,
                                help_text='Один вариант на строку. Полное название ищется автоматически.')
    auto_detect = models.BooleanField(
        'Подбирать по тексту события', default=True,
        help_text='При выключенной отметке соорганизатора можно выбрать вручную.',
    )
    logo = models.ImageField('Логотип', upload_to='event-partners/', blank=True, validators=[
        FileExtensionValidator(('png', 'webp', 'jpg', 'jpeg')), validate_partner_logo_size,
    ])
    source_url = models.URLField('Источник сведений о партнёре', max_length=400, blank=True)

    class Meta:
        ordering = ('name',)
        verbose_name = 'Соорганизатор'
        verbose_name_plural = 'Соорганизаторы мероприятий'

    def __str__(self):
        return self.name


class FacultyEventQuerySet(models.QuerySet):
    def published(self):
        return self.filter(status=FacultyEvent.Status.PUBLISHED)


class FacultyEvent(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Черновик'
        PUBLISHED = 'published', 'Опубликовано'
        CANCELLED = 'cancelled', 'Отменено'

    class Format(models.TextChoices):
        IN_PERSON = 'in-person', 'Очно'
        ONLINE = 'online', 'Онлайн'
        HYBRID = 'hybrid', 'Гибридно'

    title = models.CharField('Название', max_length=240)
    description = models.TextField('Описание', blank=True)
    location = models.CharField('Место проведения', max_length=240, blank=True)
    kind = models.CharField('Тип события', max_length=20, choices=EventKind.choices, blank=True)
    start = models.DateField('Дата начала')
    end = models.DateField('Дата окончания')
    time = models.CharField('Время', max_length=5, blank=True)
    source_url = models.URLField('Первоисточник', max_length=400, unique=True, null=True, blank=True)
    is_open_day = models.BooleanField('День открытых дверей', default=False)
    is_scientific = models.BooleanField('Научное мероприятие', default=False)
    status = models.CharField('Статус', choices=Status.choices, max_length=12, default=Status.PUBLISHED)
    format = models.CharField('Формат', choices=Format.choices, max_length=12, blank=True)
    audience = models.CharField('Для кого', max_length=240, blank=True)
    organizer = models.CharField('Организатор', max_length=240, blank=True)
    partners = models.ManyToManyField(EventPartner, verbose_name='Соорганизаторы на афише', blank=True)
    detect_partners = models.BooleanField('Подбирать соорганизаторов по тексту', default=True,
                                         help_text='Поиск по названию, описанию и полю «Организатор».')
    contact_email = models.EmailField('Почта организатора', blank=True)
    agenda = models.TextField('Программа мероприятия', blank=True)
    registration_info = models.TextField('Условия участия и запись', blank=True)
    registration_deadline = models.DateField('Запись до', null=True, blank=True)
    import_snapshot = models.JSONField('Поля источника', default=dict, blank=True, editable=False)
    imported_at = models.DateTimeField('Последняя загрузка', null=True, blank=True, editable=False)
    protect_edits = models.BooleanField('Сохранить правки редактора при импорте', default=False)
    updated_at = models.DateTimeField('Изменено', auto_now=True)

    objects = FacultyEventQuerySet.as_manager()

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
        if self.status == self.Status.PUBLISHED:
            return attendance_checklist(self)

    @property
    def event_kind(self):
        return classify_event(self)

    @property
    def is_past(self):
        return self.end < timezone.localdate()

    @property
    def official_source_url(self):
        if not self.source_url:
            return ''
        try:
            source = urlsplit(self.source_url)
        except ValueError:
            return ''
        if source.scheme == 'https' and source.netloc.lower() in {'rsue.ru', 'www.rsue.ru'}:
            return self.source_url
        return ''

    def get_absolute_url(self):
        return reverse('event_detail', args=(self.pk,))

    def clean(self):
        super().clean()
        errors = {}
        if self.start and self.end and self.end < self.start:
            errors['end'] = 'Окончание не может быть раньше начала.'
        if self.registration_deadline and self.end and self.registration_deadline > self.end:
            errors['registration_deadline'] = 'Дата записи не может быть позже окончания события.'
        if self.time and not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', self.time):
            errors['time'] = 'Укажи время в формате ЧЧ:ММ, например 12:30.'
        if errors:
            raise ValidationError(errors)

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

    @property
    def public_source_url(self):
        return public_web_url(self.source_url)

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


class AccountProfile(models.Model):
    class Role(models.TextChoices):
        APPLICANT = 'applicant', 'Абитуриент'
        STUDENT = 'student', 'Студент'
        OTHER = 'other', 'Другое'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='faculty_profile')
    patronymic = models.CharField('Отчество', max_length=150, blank=True)
    email = models.EmailField('Электронная почта', unique=True)
    role = models.CharField('Кто вы', choices=Role.choices, max_length=12, default=Role.OTHER)
    newsletter_key = models.UUIDField(default=uuid4, editable=False)
    newsletter_requested_at = models.DateTimeField(null=True, blank=True, editable=False)
    newsletter_confirmed_at = models.DateTimeField(null=True, blank=True, editable=False)

    @property
    def full_name(self):
        return ' '.join(filter(None, (self.user.last_name, self.user.first_name, self.patronymic)))


class EventWatch(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='watched_events')
    event = models.ForeignKey(FacultyEvent, on_delete=models.CASCADE, related_name='watchers')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('user', 'event'), name='unique_event_watch')]


class ApplicantCampaign(models.Model):
    subject = models.CharField('Тема письма', max_length=160)
    body = models.TextField('Текст письма', max_length=10000)
    created_at = models.DateTimeField('Создана', auto_now_add=True)
    queued_at = models.DateTimeField('Поставлена в очередь', null=True, blank=True, editable=False)

    class Meta:
        verbose_name = 'Рассылка абитуриентам'
        verbose_name_plural = 'Рассылки абитуриентам'
        ordering = ('-created_at',)

    def __str__(self):
        return self.subject


class CampaignDelivery(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'В очереди'
        SENDING = 'sending', 'Отправляется'
        SENT = 'sent', 'Отправлено'
        FAILED = 'failed', 'Ошибка'
        SKIPPED = 'skipped', 'Пропущено'

    campaign = models.ForeignKey(ApplicantCampaign, on_delete=models.CASCADE, related_name='deliveries')
    profile = models.ForeignKey(AccountProfile, on_delete=models.CASCADE)
    email = models.EmailField()
    subscription_key = models.UUIDField()
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('campaign', 'profile'), name='unique_campaign_recipient')]
        indexes = [models.Index(fields=('status', 'id'))]


class QuizSettings(models.Model):
    DEFAULT_TITLE = 'Профориентационный тест'

    title = models.CharField('Название теста', max_length=150, default=DEFAULT_TITLE)
    intro = models.TextField('Описание теста', max_length=500, default='Ответь на несколько вопросов о студенческой жизни и узнай своё направление.')
    optional_count = models.PositiveSmallIntegerField('Случайных вопросов', default=5,
                                                      validators=[MinValueValidator(1), MaxValueValidator(15)])
    is_enabled = models.BooleanField('Тест доступен', default=True)

    class Meta:
        verbose_name = 'Настройки теста'
        verbose_name_plural = 'Настройки теста'

    def __str__(self):
        return self.title


class QuizDirection(models.Model):
    code = models.SlugField('Код', max_length=16, unique=True)
    title = models.CharField('Название', max_length=150)
    description = models.TextField('Текст результата', max_length=1500)
    is_active = models.BooleanField('Включено', default=True)

    class Meta:
        verbose_name = 'Результат теста'
        verbose_name_plural = 'Результаты теста'
        ordering = ('code',)

    def __str__(self):
        return self.title


class QuizQuestion(models.Model):
    text = models.CharField('Вопрос', max_length=350)
    required_for = models.ForeignKey(
        QuizDirection, verbose_name='Обязательный блок', on_delete=models.PROTECT, null=True, blank=True,
        related_name='required_questions', help_text='Один случайный вопрос из каждого заполненного блока попадёт в тест.',
    )
    is_active = models.BooleanField('Включён', default=True)

    class Meta:
        verbose_name = 'Вопрос теста'
        verbose_name_plural = 'Вопросы теста'

    def __str__(self):
        return self.text


class QuizChoice(models.Model):
    question = models.ForeignKey(QuizQuestion, on_delete=models.CASCADE, related_name='choices')
    text = models.CharField('Вариант ответа', max_length=250)
    direction = models.ForeignKey(QuizDirection, verbose_name='Баллы в пользу', on_delete=models.PROTECT)
    points = models.PositiveSmallIntegerField('Баллы', default=1, validators=[MinValueValidator(1), MaxValueValidator(10)])


class QuizAttempt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='quiz_attempts')
    questions = models.JSONField()
    result = models.JSONField(default=dict, blank=True)
    started_automatically = models.BooleanField(default=False, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Попытка теста'
        verbose_name_plural = 'Попытки и сброс теста'
        ordering = ('-pk',)
        constraints = [models.UniqueConstraint(fields=('user',), condition=models.Q(started_automatically=True),
                                               name='unique_automatic_quiz_attempt')]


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
