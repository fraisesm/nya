from html import unescape

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.text import Truncator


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
