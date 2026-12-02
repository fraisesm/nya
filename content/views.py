from django.contrib.messages.views import SuccessMessageMixin
from django.http import QueryDict
from django.urls import reverse
from django.views.generic import DetailView, FormView, ListView, TemplateView

from .forms import FeedbackForm, NewsFilterForm, ProgramFilterForm, SearchForm
from .models import Department, Document, NewsPost, Program
from .search import filter_text


class SectionView(TemplateView):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        slug = context['section']['slug']

        if slug == 'about':
            context['departments'] = Department.objects.filter(is_published=True)
        elif slug == 'directions':
            context.update(self.get_catalog_context())
        elif slug in Document.Section.values:
            context['documents'] = Document.objects.filter(section=slug, is_published=True)

        return context

    def get_catalog_context(self):
        form = ProgramFilterForm(self.request.GET, label_suffix='')
        programs = Program.objects.filter(is_published=True).select_related('department')
        context = {'filter_form': form}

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
            programs=filter_text(programs, query, 'title', 'code'),
            active_query=query,
            active_level=Program.EducationLevel(level).label if level else '',
            active_department=department,
            has_filters=bool(query or level or department),
        )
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
                    Program.objects.filter(is_published=True), query, 'title', 'code', 'description'
                ),
                documents=filter_text(
                    Document.objects.filter(is_published=True, section__in=Document.Section.values),
                    query,
                    'title',
                ),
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
    template_name = 'home.html'

    def get_context_data(self, **kwargs):
        latest_news = NewsPost.objects.published().select_related('category')[:3]
        return super().get_context_data(latest_news=latest_news, **kwargs)


class NewsListView(ListView):
    context_object_name = 'news_posts'
    paginate_by = 10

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
        return context


class NewsDetailView(DetailView):
    queryset = NewsPost.objects.published().select_related('category')
    context_object_name = 'post'
    template_name = 'sections/news_detail.html'
