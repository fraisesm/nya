from io import BytesIO

from django import forms
from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.forms.models import BaseInlineFormSet
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from django.views.decorators.http import require_http_methods, require_safe

from .assistant_log import unanswered_suggestions
from .event_checklists import EventKind
from .event_import import IMPORTED_FIELDS
from .flyers import FORMATS, PARTNER_LIMIT, flyer_partners, public_event_url, render_flyer
from .mailing import queue_campaign, subscriber_profiles
from .models import (
    ApplicantCampaign, AssistantQuestion, CampaignDelivery, Department, Document, EventPartner, FacultyEvent, FacultyProject, FeedbackMessage,
    NewsCategory, NewsPost, Program, QuizAttempt, QuizChoice, QuizDirection, QuizQuestion, QuizSettings, SiteSuggestion,
)
from .search import filter_text


EDITOR_GROUP = 'Редакторы сайта'


class AdministratorOnly:
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


User = get_user_model()
admin.site.unregister(User)
admin.site.unregister(Group)


@admin.register(User)
class FacultyUserAdmin(AdministratorOnly, UserAdmin):
    actions = ('grant_editor', 'revoke_editor')

    @admin.action(description='Выдать права редактора сайта', permissions=['change'])
    @transaction.atomic
    def grant_editor(self, request, queryset):
        group = Group.objects.get(name=EDITOR_GROUP)
        changed = 0
        for user in queryset.filter(is_superuser=False):
            user.groups.add(group)
            if not user.is_staff:
                user.is_staff = True
                user.save(update_fields=['is_staff'])
            self.log_change(request, user, 'Выданы права редактора сайта.')
            changed += 1
        self.message_user(request, f'Права редактора выданы: {changed}.', messages.SUCCESS)

    @admin.action(description='Отозвать права редактора сайта', permissions=['change'])
    @transaction.atomic
    def revoke_editor(self, request, queryset):
        group = Group.objects.get(name=EDITOR_GROUP)
        changed = 0
        for user in queryset.filter(is_superuser=False, groups=group):
            user.groups.remove(group)
            if user.is_staff and not (user.groups.exists() or user.user_permissions.exists()):
                user.is_staff = False
                user.save(update_fields=['is_staff'])
            self.log_change(request, user, 'Отозваны права редактора сайта.')
            changed += 1
        self.message_user(request, f'Права редактора отозваны: {changed}.', messages.SUCCESS)


@admin.register(Group)
class FacultyGroupAdmin(AdministratorOnly, GroupAdmin):
    pass


@admin.register(AssistantQuestion)
class AssistantQuestionAdmin(AdministratorOnly, admin.ModelAdmin):
    change_list_template = 'admin/assistant_questions.html'
    list_display = ('question', 'topic', 'count', 'unanswered_count', 'last_asked')
    list_display_links = None
    list_filter = ('topic', 'last_asked')
    search_fields = ('question',)

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context=extra_context)
        if 'cl' in getattr(response, 'context_data', {}):
            response.context_data.update(unanswered_suggestions())
        return response

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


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
    search_fields = ('title', 'code', 'profiles')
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
        if data.get('partners') is not None and len(data['partners']) > PARTNER_LIMIT:
            self.add_error('partners', 'На одной афише помещается до десяти соорганизаторов.')
        if not data.get('end') and data.get('start'):
            data['end'] = data['start']
        if data.get('status') == FacultyEvent.Status.PUBLISHED and not (data.get('description') or data.get('source_url')):
            self.add_error('description', 'Добавь описание перед публикацией события.')
        return data


@admin.register(EventPartner)
class EventPartnerAdmin(admin.ModelAdmin):
    list_display = ('name', 'has_logo', 'auto_detect', 'event_count', 'source_url')
    search_fields = ('name', 'keywords')

    def get_search_results(self, request, queryset, search_term):
        return filter_text(queryset, search_term.strip(), *self.search_fields), False

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(used_in=Count('facultyevent')).order_by('-used_in', 'name')

    @admin.display(description='Выбрано вручную', ordering='used_in')
    def event_count(self, obj):
        return obj.used_in

    @admin.display(description='Логотип загружен', boolean=True)
    def has_logo(self, obj):
        return bool(obj.logo)


@admin.register(FacultyEvent)
class FacultyEventAdmin(admin.ModelAdmin):
    form = FacultyEventForm
    list_display = ('title', 'start', 'end', 'time', 'get_status', 'kind', 'watch_count', 'imported_at')
    list_filter = (EventPeriodFilter, 'status', 'kind', 'format', 'is_open_day', 'is_scientific',
                   'protect_edits', ('source_url', admin.EmptyFieldListFilter))
    search_fields = ('title', 'description', 'location', 'source_url')
    readonly_fields = ('flyer_link', 'imported_at', 'source_fields', 'watch_count', 'updated_at')
    save_on_top = True
    filter_horizontal = ('partners',)
    fieldsets = (
        (None, {'fields': ('title', 'status', 'kind', 'description', 'flyer_link')}),
        ('Дата и место', {'fields': (('start', 'end', 'time'), ('format', 'location'))}),
        ('Участие', {'fields': ('audience', ('organizer', 'contact_email'), 'detect_partners', 'partners', 'agenda',
                                'registration_info', 'registration_deadline')}),
        ('Рубрики и отслеживание', {'fields': (('is_open_day', 'is_scientific'), ('watch_count', 'updated_at'))}),
        ('Первоисточник и импорт', {'fields': ('source_url', 'protect_edits', 'imported_at', 'source_fields')}),
    )

    def get_changeform_initial_data(self, request):
        return {**super().get_changeform_initial_data(request), 'status': FacultyEvent.Status.DRAFT}

    def get_urls(self):
        return [
            path('<int:object_id>/flyer/', self.admin_site.admin_view(require_safe(self.flyer)),
                 name='content_facultyevent_flyer'),
        ] + super().get_urls()

    @admin.display(description='Афиша')
    def flyer_link(self, obj):
        if not obj or not obj.pk:
            return 'Сохрани событие, чтобы открыть макет.'
        href = reverse('admin:content_facultyevent_flyer', args=[obj.pk], current_app=self.admin_site.name)
        return format_html('<a class="button" href="{}">Собрать афишу</a>', href)

    def flyer(self, request, object_id):
        event = self.get_object(request, object_id)
        if not event:
            raise Http404
        if not self.has_change_permission(request, event):
            raise PermissionDenied
        output = request.GET.get('format')
        public_url = public_event_url(request, event) if event.status == FacultyEvent.Status.PUBLISHED else ''
        if not output:
            request.current_app = self.admin_site.name
            return TemplateResponse(request, 'admin/event_flyer.html', {
                **self.admin_site.each_context(request), 'title': 'Афиша мероприятия', 'event': event,
                'public_url': public_url, 'partners': flyer_partners(event),
            })
        if output not in FORMATS:
            raise Http404
        if output != 'preview' and not public_url:
            return HttpResponseBadRequest('Выгрузка доступна для опубликованного мероприятия с публичной ссылкой.')
        try:
            data = render_flyer(event, output, public_url)
        except ValueError as error:
            return HttpResponseBadRequest(str(error), content_type='text/plain; charset=utf-8')
        if output == 'preview':
            return HttpResponse(data, content_type='image/png')
        content_type = 'application/pdf' if output == 'pdf' else 'image/png'
        return FileResponse(BytesIO(data), as_attachment=True, filename=f'ktiib-event-{event.pk}.{output}',
                            content_type=content_type)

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
        changed = set(form.changed_data) - {'partners'}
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
    exclude = ('intro',)

    def has_add_permission(self, request):
        return not QuizSettings.objects.exists() and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    change_list_template = 'admin/quiz_results.html'
    list_display = ('user', 'outcome', 'created_at', 'completed_at')
    list_display_links = None
    list_select_related = ('user',)
    search_fields = ('user__username', 'user__email')
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def get_list_display(self, request):
        fields = super().get_list_display(request)
        if self.has_delete_permission(request):
            return (*fields, 'reset_user_link')
        return fields

    def changelist_view(self, request, extra_context=None):
        return super().changelist_view(request, {
            **(extra_context or {}), 'can_reset_quiz': self.has_delete_permission(request),
        })

    @admin.display(description='Результат')
    def outcome(self, obj):
        return (obj.result or {}).get('title') or 'В процессе'

    @admin.display(description='Сброс')
    def reset_user_link(self, obj):
        url = reverse('admin:content_quizattempt_reset_user', args=(obj.user_id,), current_app=self.admin_site.name)
        return format_html('<a href="{}" aria-label="Сбросить тест пользователя {}">Сбросить</a>', url, obj.user)

    def get_urls(self):
        reset = self.admin_site.admin_view(require_http_methods(['GET', 'POST'])(self.reset_results))
        return [
            path('reset/', reset, name='content_quizattempt_reset_all'),
            path('reset/<int:user_id>/', reset, name='content_quizattempt_reset_user'),
            *super().get_urls(),
        ]

    def reset_results(self, request, user_id=None):
        if not (self.has_view_permission(request) and self.has_delete_permission(request)):
            raise PermissionDenied

        request.current_app = self.admin_site.name
        attempts = self.get_queryset(request)
        target = None
        if user_id is not None:
            target = get_object_or_404(get_user_model(), pk=user_id)
            attempts = attempts.filter(user=target)

        if request.method == 'POST':
            with transaction.atomic():
                self.log_deletions(request, attempts)
                _, removed = attempts.delete()
            self.message_user(request, f'Сброшено попыток: {removed.get(QuizAttempt._meta.label, 0)}.', messages.SUCCESS)
            return redirect(reverse('admin:content_quizattempt_changelist', current_app=self.admin_site.name))

        return TemplateResponse(request, 'admin/confirm_quiz_reset.html', {
            **self.admin_site.each_context(request),
            'title': 'Сбросить тест пользователя' if target else 'Сбросить тест у всех пользователей',
            'target': target,
            'attempt_count': attempts.count(),
        })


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
