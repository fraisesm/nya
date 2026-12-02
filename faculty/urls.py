from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path

from content.views import FeedbackView, HomeView, NewsDetailView, NewsListView, SearchView, SectionView

from .sections import SECTIONS

urlpatterns = [
    path('', HomeView.as_view(), name='home'),
    path('search/', SearchView.as_view(), name='search'),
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

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
