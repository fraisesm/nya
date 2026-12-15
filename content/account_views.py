from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .account_forms import (
    ApplicationForm, ApplicationReplyForm, PlanForm, ProjectForm, SubscriptionsForm, SuggestionForm,
)
from .models import AdmissionPlan, FacultyProject, Program, ProjectApplication, SiteSuggestion, Subscription
from .updates import subscription_feed


def register(request):
    if request.user.is_authenticated:
        return redirect('account')
    next_url = request.POST.get('next', request.GET.get('next', ''))
    if not url_has_allowed_host_and_scheme(next_url, {request.get_host()}, require_https=request.is_secure()):
        next_url = ''
    form = UserCreationForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.save())
        return redirect(next_url or 'account')
    return render(request, 'account/auth.html', {'form': form, 'title': 'Регистрация', 'next': next_url})


@login_required
def account(request):
    return render(request, 'account/index.html', {
        'title': 'Личный кабинет',
        'projects': request.user.faculty_projects.all()[:12],
        'applications': request.user.project_applications.select_related('project')[:12],
    })


def projects(request):
    projects = FacultyProject.objects.filter(is_open=True)
    return render(request, 'account/projects.html', {
        'title': 'Доска проектов',
        'project_page': Paginator(projects, 15).get_page(request.GET.get('page')),
    })


@login_required
def new_project(request):
    form = ProjectForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        project = form.save(commit=False)
        project.owner = request.user
        project.save()
        return redirect('faculty-project', pk=project.pk)
    return render(request, 'account/form.html', {'form': form, 'title': 'Новый проект', 'submit': 'Опубликовать проект'})


def project_detail(request, pk):
    project = get_object_or_404(FacultyProject.objects.select_related('owner'), pk=pk)
    is_owner = request.user.pk == project.owner_id
    application = None
    if request.user.is_authenticated and not is_owner:
        application = project.applications.filter(applicant=request.user).first()
    if not project.is_open and not (is_owner or application):
        return render(request, 'account/project_closed.html', {'title': 'Приём откликов закрыт'}, status=404)
    return render(request, 'account/project.html', {
        'title': project.title,
        'project': project, 'is_owner': is_owner, 'application': application, 'form': ApplicationForm(),
        'applications': project.applications.select_related('applicant') if is_owner else (),
    })


@login_required
@require_POST
def apply_project(request, pk):
    form = ApplicationForm(request.POST)
    with transaction.atomic():
        project = get_object_or_404(FacultyProject.objects.select_for_update(), pk=pk, is_open=True)
        if project.owner_id == request.user.pk:
            return HttpResponseBadRequest('Нельзя откликнуться на собственный проект.')
        if form.is_valid():
            ProjectApplication.objects.get_or_create(
                project=project, applicant=request.user, defaults={'message': form.cleaned_data['message']},
            )
            return redirect('faculty-project', pk=project.pk)
    return render(request, 'account/project.html', {'title': project.title, 'project': project, 'form': form}, status=400)


@login_required
@require_POST
def close_project(request, pk):
    if not FacultyProject.objects.filter(pk=pk, owner=request.user).update(is_open=False):
        raise Http404
    return redirect('faculty-project', pk=pk)


@login_required
def reply_project(request, pk):
    application = get_object_or_404(ProjectApplication, pk=pk, project__owner=request.user)
    form = ApplicationReplyForm(request.POST if request.method == 'POST' else None, instance=application)
    if request.method == 'POST' and form.is_valid():
        ProjectApplication.objects.filter(pk=application.pk).update(response=form.cleaned_data['response'])
        return redirect('faculty-project', pk=application.project_id)
    return render(request, 'account/form.html', {'form': form, 'title': 'Ответ на отклик', 'submit': 'Сохранить ответ'})


@login_required
def admission_plan(request):
    plan = AdmissionPlan.objects.filter(user=request.user).first()
    initial = {'completed': plan.completed, 'questions': plan.questions} if plan else {}
    form = PlanForm(request.POST if request.method == 'POST' else None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        AdmissionPlan.objects.update_or_create(user=request.user, defaults=form.cleaned_data)
        messages.success(request, 'План сохранён.')
        return redirect('admission-plan')
    return render(request, 'account/plan.html', {
        'title': 'План поступления', 'form': form,
        'favorites': plan.favorites.filter(is_published=True).select_related('department') if plan else (),
    })


@login_required
@require_POST
def favorite_program(request, pk):
    action = request.POST.get('action')
    if action == 'save':
        program = get_object_or_404(Program, pk=pk, is_published=True)
        plan, _ = AdmissionPlan.objects.get_or_create(user=request.user)
        plan.favorites.add(program)
        if request.POST.get('catalog') == '1':
            return redirect(f"{reverse('directions')}#program-{pk}")
    elif action == 'remove':
        plan = AdmissionPlan.objects.filter(user=request.user).first()
        if plan:
            plan.favorites.remove(pk)
    else:
        return HttpResponseBadRequest('Неизвестное действие.')
    return redirect('admission-plan')


@login_required
def subscriptions(request):
    subscriptions = request.user.faculty_subscriptions.all()
    form = SubscriptionsForm(request.POST if request.method == 'POST' else None,
                             initial={'topics': [entry.topic for entry in subscriptions]})
    if request.method == 'POST' and form.is_valid():
        topics = form.cleaned_data['topics']
        with transaction.atomic():
            request.user.faculty_subscriptions.exclude(topic__in=topics).delete()
            for topic in topics:
                Subscription.objects.get_or_create(user=request.user, topic=topic)
        messages.success(request, 'Подписки сохранены.')
        return redirect('subscriptions')
    return render(request, 'account/subscriptions.html', {
        'title': 'Подписки', 'form': form, 'updates': list(subscription_feed(subscriptions)),
    })


@login_required
def suggestions(request):
    form = SuggestionForm(request.POST if request.method == 'POST' else None,
                          initial={'page': request.GET.get('page', '')[:300]})
    if request.method == 'POST' and form.is_valid():
        suggestion = form.save(commit=False)
        suggestion.user = request.user
        suggestion.save()
        messages.success(request, 'Предложение отправлено.')
        return redirect('suggestions')
    items = Paginator(request.user.site_suggestions.all(), 15).get_page(request.GET.get('p'))
    return render(request, 'account/suggestions.html', {'title': 'Предложения по сайту', 'form': form, 'items': items})
