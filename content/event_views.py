from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import EventWatch, FacultyEvent


@login_required
@require_POST
def watch_event(request, pk):
    action = request.POST.get('action')
    event = get_object_or_404(FacultyEvent.objects.exclude(status=FacultyEvent.Status.DRAFT), pk=pk)
    if action == 'follow' and event.status == FacultyEvent.Status.PUBLISHED and not event.is_past:
        EventWatch.objects.get_or_create(user=request.user, event=event)
        messages.success(request, 'Событие добавлено в кабинет.')
    elif action == 'unfollow':
        EventWatch.objects.filter(user=request.user, event=event).delete()
        messages.success(request, 'Событие удалено из списка отслеживания.')
    else:
        return HttpResponseBadRequest('Это событие сейчас нельзя добавить в отслеживание.')
    if request.POST.get('return_to') == 'watched':
        return redirect('watched-events')
    return redirect(event)


@login_required
def watched_events(request):
    events = FacultyEvent.objects.filter(watchers__user=request.user).exclude(status=FacultyEvent.Status.DRAFT)
    page = Paginator(events.order_by('-watchers__created_at', '-pk'), 15).get_page(request.GET.get('page'))
    return render(request, 'account/events.html', {'title': 'Мои события', 'events_page': page})
