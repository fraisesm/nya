from datetime import timedelta

from django.contrib.messages.views import SuccessMessageMixin
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse, QueryDict
from django.urls import reverse
from django.utils import timezone
from django.views.generic import DetailView, FormView, ListView, TemplateView
from django.views.decorators.http import require_POST

from faculty.resources import FACULTY_TEACHERS, OFFICIAL_LINKS, PROGRAM_TEACHERS

from .assistant import JOKE_OFFER_AFTER, answer_question
from .assistant_log import record_question
from .flyers import flyer_partners
from .forms import FeedbackForm, NewsFilterForm, ProgramFilterForm, SearchForm
from .home import event_details, home_data
from .models import AdmissionPlan, Department, Document, EventWatch, FacultyEvent, NewsPost, Program
from .news import archive_data, article_data
from .search import filter_text


NEWS_PAGE_SIZE = 12


@require_POST
def faculty_assistant(request):
    question = request.POST.get('question', '').strip()
    if not question or len(question) > 400:
        return JsonResponse({'answer': 'Введи вопрос длиной от 1 до 400 символов.'}, status=400)
    missed = request.POST.get('misses', '')
    misses = int(missed) if missed in {'1', '2', str(JOKE_OFFER_AFTER)} else 0
    answer = answer_question(question, request.POST.get('page', ''), request.POST.get('topic', ''), misses=misses)
    record_question(question, answer['topic'], recognized=answer['recognized'])
    return JsonResponse(answer)


class SectionView(TemplateView):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        slug = context['section']['slug']

        if slug in ('about', 'departments'):
            context['departments'] = Department.objects.filter(is_published=True)
        elif slug == 'directions':
            context.update(self.get_catalog_context())
        elif slug in Document.Section.values:
            context['documents'] = Document.objects.filter(section=slug, is_published=True)
        if slug == 'teachers':
            context['faculty_teachers'] = FACULTY_TEACHERS
            context['program_teachers'] = PROGRAM_TEACHERS
        if section := context['section'].get('document_section'):
            context['documents'] = Document.objects.filter(section=section, is_published=True)
        keywords = {
            'science': ('конференци', 'исследован', 'хакатон'),
            'achievements': ('побед', 'стипендиат', 'награ', 'призер', 'призёр'),
        }.get(slug)
        if keywords:
            articles = NewsPost.objects.published()
            matches = Q()
            for keyword in keywords:
                matches |= Q(pk__in=filter_text(articles, keyword, 'title', 'body').values('pk'))
            context['topic_news'] = articles.filter(matches)[:3]
        if slug == 'science':
            today = timezone.localdate()
            scientific_events = FacultyEvent.objects.published().filter(is_scientific=True)
            context['science_events'] = scientific_events.filter(end__gte=today)[:6]
            context['recent_science_events'] = scientific_events.filter(
                end__gte=today - timedelta(days=6), end__lt=today,
            ).order_by('-end')[:6]

        return context

    def get_catalog_context(self):
        form = ProgramFilterForm(self.request.GET, label_suffix='')
        programs = Program.objects.filter(is_published=True).select_related('department')
        existing_levels = set(programs.values_list('education_level', flat=True))
        context = {
            'filter_form': form,
            'catalog_query': QueryDict('', mutable=True),
            'catalog_levels': [('', 'Все программы'), *(
                (value, label) for value, label in Program.EducationLevel.choices if value in existing_levels
            )],
        }
        if self.request.user.is_authenticated:
            plan = AdmissionPlan.objects.filter(user=self.request.user).first()
            if plan:
                context['favorite_program_ids'] = set(plan.favorites.values_list('pk', flat=True))

        if not form.is_valid():
            context['programs'] = programs.none()
            return context

        query = form.cleaned_data['q']
        level = form.cleaned_data['level']
        department = form.cleaned_data['department']

        if level:
            programs = programs.filter(education_level=level)
        if department:
            programs = programs.filter(department=department)

        context.update(
            programs=filter_text(programs, query, 'title', 'code', 'profiles', 'description'),
            active_query=query,
            active_level=Program.EducationLevel(level).label if level else '',
            active_department=department,
            has_filters=bool(query or level or department),
            active_level_value=level,
        )
        if query:
            context['catalog_query']['q'] = query
        if department:
            context['catalog_query']['department'] = f'{department.pk}'
        return context


class SearchView(TemplateView):
    template_name = 'sections/search.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = SearchForm(self.request.GET, label_suffix='')
        context.update(section={'title': 'Поиск по сайту'}, search_form=form)

        if form.is_valid() and (query := form.cleaned_data['q']):
            context.update(
                query=query,
                departments=filter_text(
                    Department.objects.filter(is_published=True), query, 'name', 'description'
                ),
                programs=filter_text(
                    Program.objects.filter(is_published=True), query, 'title', 'code', 'description', 'profiles'
                ),
                documents=filter_text(
                    Document.objects.filter(is_published=True, section__in=Document.Section.values),
                    query,
                    'title',
                ),
                news=filter_text(NewsPost.objects.published(), query, 'title', 'summary', 'body'),
                events=filter_text(FacultyEvent.objects.published(), query, 'title', 'description', 'location'),
            )

        return context


class FeedbackView(SuccessMessageMixin, FormView):
    form_class = FeedbackForm
    success_message = 'Спасибо! Твоё обращение отправлено.'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['label_suffix'] = ''
        return kwargs

    def form_valid(self, form):
        form.save()
        return super().form_valid(form)

    def get_success_url(self):
        return f"{reverse('contacts')}#feedback"


class HomeView(TemplateView):
    template_name = 'home_react.html'

    def get_context_data(self, **kwargs):
        latest_news = list(NewsPost.objects.published().select_related('category')[:NEWS_PAGE_SIZE])
        today = timezone.localdate()
        published_events = FacultyEvent.objects.published()
        upcoming_events = list(published_events.filter(end__gte=today).order_by(
            '-is_open_day', 'end', 'start', 'pk',
        )[:3])
        past_events = list(published_events.filter(end__lt=today).order_by('-end', '-start', '-pk')[:3])
        return super().get_context_data(
            latest_news=latest_news,
            upcoming_events=upcoming_events,
            past_events=past_events,
            home_data=home_data(latest_news[0] if latest_news else None, upcoming_events, past_events),
            **kwargs,
        )


class EventsView(ListView):
    template_name = 'sections/events.html'
    context_object_name = 'events'
    extra_context = {'section': {'slug': 'events', 'title': 'События'}}

    def get_queryset(self):
        return FacultyEvent.objects.published().filter(end__gte=timezone.localdate())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        archive = Paginator(FacultyEvent.objects.published().filter(end__lt=today).order_by('-end', '-start', '-pk'), 12)
        page = archive.get_page(self.request.GET.get('page'))
        route = reverse('events')

        def page_url(number):
            query = f'?page={number}' if number > 1 else ''
            return f'{route}{query}#past-events'

        context.update(
            past_events=page,
            event_previous=page_url(page.previous_page_number()) if page.has_previous() else '',
            event_next=page_url(page.next_page_number()) if page.has_next() else '',
        )
        context['event_data'] = {
            'upcoming': [event_details(event, compact=False) for event in context['events']],
            'past': [event_details(event, past=True, compact=False) for event in page],
            'previous': context['event_previous'],
            'next': context['event_next'],
            'calendar': OFFICIAL_LINKS['calendar'],
            'subscriptions': reverse('subscriptions'),
            'watchedEvents': reverse('watched-events'),
        }
        return context


class EventDetailView(DetailView):
    model = FacultyEvent
    context_object_name = 'event'
    template_name = 'sections/event_detail.html'

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_staff and self.request.user.has_perm('content.view_facultyevent'):
            return queryset
        return queryset.exclude(status=FacultyEvent.Status.DRAFT)

    def get_context_data(self, **kwargs):
        event = self.object
        source = event.official_source_url
        description = event.description
        if not description and source:
            description = NewsPost.objects.published().filter(source_url=source).values_list('body', flat=True).first()
        user = self.request.user
        return super().get_context_data(
            section={'slug': 'event-detail', 'title': event.title, 'parent_slug': 'events', 'parent_label': 'События'},
            event_description=description,
            event_partners=flyer_partners(event),
            official_event_source=source,
            event_kind=event.event_kind,
            checklist=event.checklist,
            watching=user.is_authenticated and EventWatch.objects.filter(event=event, user=user).exists(),
            **kwargs,
        )


class NewsListView(ListView):
    context_object_name = 'news_posts'
    paginate_by = NEWS_PAGE_SIZE

    def get_queryset(self):
        published_posts = NewsPost.objects.published()
        self.filter_form = NewsFilterForm(
            self.request.GET, published_posts=published_posts, label_suffix='',
        )
        if not self.filter_form.is_valid():
            return published_posts.none()

        filters = self.filter_form.cleaned_data
        posts = published_posts.select_related('category')
        if filters['category']:
            posts = posts.filter(category=filters['category'])
        if filters['year']:
            posts = posts.filter(published_at__year=filters['year'])
        if filters['sort'] == 'oldest':
            posts = posts.order_by('published_at', 'pk')
        return filter_text(posts, filters['q'], 'title', 'summary', 'body')

    def get_paginate_by(self, queryset):
        return None if self.filter_form.errors else super().get_paginate_by(queryset)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        filter_query = QueryDict(mutable=True)
        for field in self.filter_form:
            if value := field.value():
                filter_query[field.name] = value
        filters = self.filter_form.cleaned_data
        context.update(
            filter_form=self.filter_form,
            filter_query=filter_query,
            has_filters=any(filters.get(name) for name in ('q', 'year', 'category')),
        )
        if context['is_paginated']:
            context['page_numbers'] = context['paginator'].get_elided_page_range(
                context['page_obj'].number, on_each_side=1, on_ends=1
            )
        context['news_data'] = archive_data(context)
        return context


class NewsDetailView(DetailView):
    queryset = NewsPost.objects.published().select_related('category')
    context_object_name = 'post'
    template_name = 'sections/news_detail.html'

    def get_context_data(self, **kwargs):
        other_news = NewsPost.objects.published().exclude(pk=self.object.pk).select_related('category')[:4]
        return super().get_context_data(
            other_news=other_news, article_data=article_data(self.object, other_news), **kwargs,
        )
