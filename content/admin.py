from django.contrib import admin

from .models import Department, Document, FeedbackMessage, NewsCategory, NewsPost, Program
from .search import filter_text


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'display_order', 'is_published')
    search_fields = ('name',)
    list_filter = ('is_published',)


@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ('title', 'code', 'education_level', 'department', 'display_order', 'is_published')
    search_fields = ('title', 'code')
    list_filter = ('is_published', 'education_level')
    list_select_related = ('department',)


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'section', 'display_order', 'is_published')
    search_fields = ('title',)
    list_filter = ('is_published', 'section')


@admin.register(FeedbackMessage)
class FeedbackMessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'email', 'created_at', 'status')
    search_fields = ('subject', 'email')
    list_filter = ('status',)
    readonly_fields = ('name', 'email', 'subject', 'message', 'created_at')
    actions = ('mark_processed',)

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


@admin.register(NewsPost)
class NewsPostAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'published_at', 'status')
    search_fields = ('title',)
    list_filter = ('status', 'category')
    list_select_related = ('category',)

    def get_search_results(self, request, queryset, search_term):
        return filter_text(queryset, search_term.strip(), 'title'), False
