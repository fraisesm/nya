from urllib.parse import urlencode

from django.contrib.admin import AdminSite
from django.contrib.admin.apps import AdminConfig
from django.utils import timezone


CONTENT_SECTIONS = (
    ('Публикации', ('NewsPost', 'FacultyEvent', 'EventPartner', 'NewsCategory', 'FacultyProject')),
    ('Образование', ('Program', 'Department', 'Document')),
    ('Обратная связь', ('FeedbackMessage', 'SiteSuggestion', 'AssistantQuestion')),
    ('Рассылки', ('ApplicantCampaign',)),
    ('Профориентационный тест', ('QuizSettings', 'QuizDirection', 'QuizQuestion', 'QuizAttempt')),
)


class FacultyAdminConfig(AdminConfig):
    default_site = 'faculty.admin.FacultyAdminSite'


class FacultyAdminSite(AdminSite):
    site_header = 'Панель управления КТиИБ'
    site_title = 'КТиИБ · Управление сайтом'
    index_title = 'Управление сайтом'
    index_template = 'admin/faculty_index.html'

    def index(self, request, extra_context=None):
        from content.models import FacultyEvent, FeedbackMessage, NewsPost, SiteSuggestion

        apps = self.get_app_list(request)
        models = {
            entry['object_name']: entry
            for app in apps if app['app_label'] == 'content'
            for entry in app['models']
        }
        sections = []
        for title, names in CONTENT_SECTIONS:
            entries = [models[name] for name in names if name in models]
            if entries:
                sections.append({'title': title, 'entries': entries})

        metrics = []
        counts = (
            (FeedbackMessage, 'Новые обращения', {'status': FeedbackMessage.Status.NEW}, {'status__exact': FeedbackMessage.Status.NEW}),
            (SiteSuggestion, 'Новые предложения', {'status': SiteSuggestion.Status.NEW}, {'status__exact': SiteSuggestion.Status.NEW}),
            (NewsPost, 'Черновики новостей', {'status': NewsPost.Status.DRAFT}, {'status__exact': NewsPost.Status.DRAFT}),
            (FacultyEvent, 'Предстоящие события', {'end__gte': timezone.localdate(), 'status': FacultyEvent.Status.PUBLISHED},
             {'period': 'upcoming', 'status__exact': FacultyEvent.Status.PUBLISHED}),
        )
        for model, label, filters, query in counts:
            entry = models.get(model.__name__)
            if entry and entry['admin_url']:
                queryset = self.get_model_admin(model).get_queryset(request)
                metric = {
                    'label': label,
                    'count': queryset.filter(**filters).count(),
                    'url': f"{entry['admin_url']}?{urlencode(query)}",
                }
                metrics.append(metric)
                if model in (FeedbackMessage, SiteSuggestion):
                    entry['new_metric'] = metric

        return super().index(request, {
            'faculty_sections': sections,
            'faculty_metrics': metrics,
            'other_apps': [app for app in apps if app['app_label'] != 'content'],
            **(extra_context or {}),
        })
