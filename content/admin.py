from django import forms
from django.contrib import admin, messages
from django.db.models import Count, Q
from django.forms.models import BaseInlineFormSet
from django.core.exceptions import ValidationError
from django.template.response import TemplateResponse
from django.utils import timezone
from django.utils.html import format_html, format_html_join

from .event_checklists import EventKind
from .event_import import IMPORTED_FIELDS
from .mailing import queue_campaign, subscriber_profiles
from .models import (
    ApplicantCampaign, CampaignDelivery, Department, Document, FacultyEvent, FacultyProject, FeedbackMessage,
    NewsCategory, NewsPost, Program, QuizChoice, QuizDirection, QuizQuestion, QuizSettings, SiteSuggestion,
)
from .search import filter_text


def status_label(obj):
    return format_html('<span class="faculty-admin-status" data-status="{}">{}</span>',
                       obj.status, obj.get_status_display())


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'display_order', 'is_published')
    search_fields = ('name',)
    list_filter = ('is_published',)


@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ('title', 'code', 'education_level', 'department', 'display_order', 'is_published')
    search_fields = ('title', 'code')
    list_filter = ('is_published', 'education_level', 'department')
    list_select_related = ('department',)


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'section', 'display_order', 'is_published')
    search_fields = ('title',)
    list_filter = ('is_published', 'section')


@admin.register(FeedbackMessage)
class FeedbackMessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'name', 'email', 'created_at', 'display_status')
    search_fields = ('subject', 'name', 'email')
    list_filter = ('status',)
    readonly_fields = ('name', 'email', 'subject', 'message', 'created_at')
    actions = ('mark_processed',)

    @admin.display(description='Статус', ordering='status')
    def display_status(self, obj):
        return status_label(obj)

    def has_add_permission(self, request):
        return False

    @admin.action(description='Отметить как обработанные', permissions=['change'])
    def mark_processed(self, request, queryset):
        updated = queryset.filter(status=FeedbackMessage.Status.NEW).update(
            status=FeedbackMessage.Status.PROCESSED
        )
        self.message_user(request, f'Обращений отмечено как обработанные: {updated}.')


@admin.register(NewsCategory)
class NewsCategoryAdmin(admin.ModelAdmin):
    search_fields = ('name',)


class EventPeriodFilter(admin.SimpleListFilter):
    title = 'Период'
    parameter_name = 'period'

    def lookups(self, request, model_admin):
        return (('upcoming', 'Предстоящие'), ('past', 'Прошедшие'))

    def queryset(self, request, queryset):
        today = timezone.localdate()
        if self.value() == 'upcoming':
            return queryset.filter(end__gte=today)
        if self.value() == 'past':
            return queryset.filter(end__lt=today)
        return queryset


class FacultyEventForm(forms.ModelForm):
    class Meta:
        model = FacultyEvent
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['end'].required = False
        self.fields['end'].help_text = 'Оставь пустым для однодневного события.'
        self.fields['protect_edits'].help_text = 'Правки импортируемых полей включают защиту. Сними отметку отдельным сохранением, чтобы вернуть автоматическое обновление.'

    def clean(self):
        data = super().clean()
        if not data.get('end') and data.get('start'):
            data['end'] = data['start']
        if data.get('status') == FacultyEvent.Status.PUBLISHED and not (data.get('description') or data.get('source_url')):
            self.add_error('description', 'Добавь описание перед публикацией события.')
        return data


@admin.register(FacultyEvent)
class FacultyEventAdmin(admin.ModelAdmin):
    form = FacultyEventForm
    list_display = ('title', 'start', 'end', 'time', 'get_status', 'kind', 'watch_count', 'imported_at')
    list_filter = (EventPeriodFilter, 'status', 'kind', 'format', 'is_open_day', 'is_scientific',
                   'protect_edits', ('source_url', admin.EmptyFieldListFilter))
    search_fields = ('title', 'description', 'location', 'source_url')
    readonly_fields = ('imported_at', 'source_fields', 'watch_count', 'updated_at')
    save_on_top = True
    fieldsets = (
        (None, {'fields': ('title', 'status', 'kind', 'description')}),
        ('Дата и место', {'fields': (('start', 'end', 'time'), ('format', 'location'))}),
        ('Участие', {'fields': ('audience', ('organizer', 'contact_email'), 'agenda', 'registration_info', 'registration_deadline')}),
        ('Рубрики и отслеживание', {'fields': (('is_open_day', 'is_scientific'), ('watch_count', 'updated_at'))}),
        ('Первоисточник и импорт', {'fields': ('source_url', 'protect_edits', 'imported_at', 'source_fields')}),
    )

    def get_changeform_initial_data(self, request):
        return {**super().get_changeform_initial_data(request), 'status': FacultyEvent.Status.DRAFT}

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(num_watchers=Count('watchers'))

    @admin.display(description='Статус', ordering='status')
    def get_status(self, obj):
        return status_label(obj)

    @admin.display(description='Отслеживают', ordering='num_watchers')
    def watch_count(self, obj):
        return obj.num_watchers if obj else 0

    @admin.display(description='Последние данные источника')
    def source_fields(self, obj):
        if not obj or not obj.import_snapshot:
            return 'Данные ещё не загружены.'
        fields = {field.name: field.verbose_name for field in FacultyEvent._meta.fields}
        return format_html('<dl>{}</dl>', format_html_join('', '<dt>{}</dt><dd>{}</dd>', (
            (fields[key], ('Да' if value else 'Нет') if isinstance(value, bool) else value or '—')
            for key, value in obj.import_snapshot.items()
        )))

    def save_model(self, request, obj, form, change):
        changed = set(form.changed_data)
        if 'start' in changed and not form['end'].value():
            changed.add('end')
        if 'kind' in changed and obj.kind:
            obj.is_open_day = obj.kind == EventKind.OPEN_DAY
            changed.add('is_open_day')
        if obj.source_url and changed.intersection(IMPORTED_FIELDS) and 'protect_edits' not in changed:
            obj.protect_edits = True
            changed.add('protect_edits')
        if change:
            obj.save(update_fields=changed | {'updated_at'})
        else:
            super().save_model(request, obj, form, change)

    def get_search_results(self, request, queryset, search_term):
        return filter_text(queryset, search_term.strip(), *self.search_fields), False


@admin.register(ApplicantCampaign)
class ApplicantCampaignAdmin(admin.ModelAdmin):
    list_display = ('subject', 'created_at', 'queued_at', 'delivery_summary')
    search_fields = ('subject',)
    readonly_fields = ('queued_at', 'delivery_summary')
    actions = ('queue_selected',)

    def get_queryset(self, request):
        annotations = {f'count_{status}': Count('deliveries', filter=Q(deliveries__status=status))
                       for status in CampaignDelivery.Status.values}
        return super().get_queryset(request).annotate(**annotations)

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.queued_at:
            return (*self.readonly_fields, 'subject', 'body')
        return self.readonly_fields

    @admin.display(description='Доставка')
    def delivery_summary(self, obj):
        if not obj or not obj.queued_at:
            return 'Черновик'
        return ', '.join(f'{label.lower()}: {getattr(obj, f"count_{status}")}'
                         for status, label in CampaignDelivery.Status.choices)

    @admin.action(description='Поставить рассылку в очередь', permissions=['change'])
    def queue_selected(self, request, queryset):
        campaign = queryset.filter(queued_at__isnull=True).first()
        if queryset.count() != 1 or not campaign:
            self.message_user(request, 'Выбери один черновик рассылки.', messages.WARNING)
            return None
        if request.POST.get('confirm_queue') == 'yes':
            count = queue_campaign(campaign)
            if count:
                self.message_user(request, f'Писем в очереди: {count}.')
            else:
                self.message_user(request, 'Рассылка уже в очереди или подписчиков пока нет.', messages.WARNING)
            return None
        request.current_app = self.admin_site.name
        return TemplateResponse(request, 'admin/confirm_campaign.html', {
            **self.admin_site.each_context(request), 'title': 'Подтверждение рассылки',
            'campaign': campaign, 'recipient_count': subscriber_profiles().count(),
        })


class QuizChoiceFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors) or not self.instance.is_active:
            return
        directions = [form.cleaned_data['direction'] for form in self.forms
                      if form.cleaned_data.get('direction') and not form.cleaned_data.get('DELETE')]
        if sum(direction.is_active for direction in directions) < 2:
            raise ValidationError('Для включённого вопроса нужны хотя бы два ответа с доступными результатами.')
        if self.instance.required_for and self.instance.required_for not in directions:
            raise ValidationError('Добавь ответ, который даёт баллы результату обязательного блока.')


class QuizChoiceInline(admin.TabularInline):
    model = QuizChoice
    formset = QuizChoiceFormSet
    verbose_name = 'Вариант ответа'
    verbose_name_plural = 'Варианты ответа'
    extra = 2


@admin.register(QuizQuestion)
class QuizQuestionAdmin(admin.ModelAdmin):
    list_display = ('text', 'required_for', 'is_active')
    list_filter = ('is_active', 'required_for')
    search_fields = ('text', 'choices__text')
    list_select_related = ('required_for',)
    inlines = (QuizChoiceInline,)


@admin.register(QuizDirection)
class QuizDirectionAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'is_active')
    search_fields = ('title', 'code')


@admin.register(QuizSettings)
class QuizSettingsAdmin(admin.ModelAdmin):
    list_display = ('title', 'optional_count', 'is_enabled')

    def has_add_permission(self, request):
        return not QuizSettings.objects.exists() and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(NewsPost)
class NewsPostAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'published_at', 'display_status')
    search_fields = ('title', 'summary', 'body', 'source_url')
    list_filter = ('status', 'category', ('source_url', admin.EmptyFieldListFilter))
    list_select_related = ('category',)
    date_hierarchy = 'published_at'
    fieldsets = (
        (None, {'fields': ('title', 'summary', 'body')}),
        ('Публикация', {'fields': ('status', 'category', 'published_at', 'source_url')}),
        ('Иллюстрация', {'fields': ('photo', 'photo_alt')}),
    )

    @admin.display(description='Статус', ordering='status')
    def display_status(self, obj):
        return status_label(obj)

    def get_search_results(self, request, queryset, search_term):
        return filter_text(queryset, search_term.strip(), *self.search_fields), False


@admin.register(FacultyProject)
class FacultyProjectAdmin(admin.ModelAdmin):
    list_display = ('title', 'kind', 'owner', 'is_open', 'created_at')
    list_filter = ('is_open', 'kind')
    list_select_related = ('owner',)
    search_fields = ('title', 'description', 'owner__username')
    readonly_fields = ('owner', 'created_at')

    def has_add_permission(self, request):
        return False


@admin.register(SiteSuggestion)
class SiteSuggestionAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'created_at', 'status')
    list_filter = ('status',)
    list_select_related = ('user',)
    search_fields = ('title', 'description', 'page')
    readonly_fields = ('user', 'title', 'page', 'description', 'created_at')

    def has_add_permission(self, request):
        return False
