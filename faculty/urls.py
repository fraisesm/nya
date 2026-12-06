from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from content.views import EventDetailView, EventsView, FeedbackView, HomeView, NewsDetailView, NewsListView, SearchView, SectionView, faculty_assistant

from .sections import ABOUT_PAGES, DOCUMENT_PAGES, SECTIONS

urlpatterns = [
    path('', include('content.account_urls')),
    path('', HomeView.as_view(), name='home'),
    path('search/', SearchView.as_view(), name='search'),
    path('assistant/', faculty_assistant, name='faculty-assistant'),
    path('events/', EventsView.as_view(), name='events'),
    path('events/<int:pk>/', EventDetailView.as_view(), name='event_detail'),
    path('admin/', admin.site.urls),
    path('news/<int:pk>/', NewsDetailView.as_view(), name='news_detail'),
]

section_views = {'contacts': FeedbackView, 'news': NewsListView}

urlpatterns += [
    path(
        f"{section['slug']}/",
        section_views.get(section['slug'], SectionView).as_view(
            template_name=f"sections/{section['slug']}.html",
            extra_context={'section': section},
        ),
        name=section['slug'],
    )
    for section in SECTIONS
]

urlpatterns += [
    path(f'about/{slug}/', SectionView.as_view(
        template_name='sections/about.html',
        extra_context={'section': {'slug': slug, 'title': title, 'parent_slug': 'about',
                                   'parent_label': 'О факультете'}, 'about_topic': slug},
    ), name=slug)
    for slug, title in ABOUT_PAGES.items()
]

urlpatterns += [
    path(f'{parent}/documents/', SectionView.as_view(
        template_name='sections/documents.html',
        extra_context={'section': {'slug': slug, 'title': title, 'parent_slug': parent,
                                   'parent_label': parent_label, 'document_section': parent}},
    ), name=slug)
    for slug, (parent, title, parent_label) in DOCUMENT_PAGES.items()
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
