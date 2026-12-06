from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html

from .models import (
    Department, Document, FacultyEvent, FacultyProject, FeedbackMessage, NewsCategory, NewsPost, Program, SiteSuggestion,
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


@admin.register(FacultyEvent)
class FacultyEventAdmin(admin.ModelAdmin):
    list_display = ('title', 'start', 'end', 'time', 'kind', 'is_open_day', 'is_scientific')
    list_filter = (EventPeriodFilter, 'kind', 'is_open_day', 'is_scientific')
    search_fields = ('title', 'description', 'location', 'source_url')

    def get_search_results(self, request, queryset, search_term):
        return filter_text(queryset, search_term.strip(), *self.search_fields), False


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
