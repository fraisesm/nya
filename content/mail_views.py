from datetime import timedelta
from uuid import uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.mail import send_mail
from django.db.models import Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from .mailing import MAIL_ERRORS, subscription_path
from .models import AccountProfile


@login_required
@require_POST
def mail_preferences(request):
    profile = AccountProfile.objects.filter(user=request.user).first()
    if not profile:
        return redirect('account-profile')
    action = request.POST.get('action')
    if action == 'unsubscribe':
        revoke(profile)
        messages.success(request, 'Подписка на письма отключена.')
    elif action == 'subscribe' and profile.role == AccountProfile.Role.APPLICANT:
        request_confirmation(request, profile)
    else:
        raise Http404
    return redirect(f"{reverse('subscriptions')}#applicant-mail")


def request_confirmation(request, profile):
    now = timezone.now()
    key = uuid4()
    eligible = AccountProfile.objects.filter(pk=profile.pk, role=AccountProfile.Role.APPLICANT,
                                             email=profile.email, newsletter_confirmed_at__isnull=True)
    eligible = eligible.filter(Q(newsletter_requested_at__isnull=True) | Q(newsletter_requested_at__lt=now - timedelta(minutes=5)))
    if not eligible.update(newsletter_key=key, newsletter_requested_at=now):
        messages.info(request, 'Подписка уже подтверждена или письмо было отправлено недавно.')
        return
    profile.newsletter_key = key
    url = request.build_absolute_uri(subscription_path(profile, 'confirm'))
    try:
        if not send_mail('Подтверждение подписки КТиИБ', f'Подтверди подписку на письма для абитуриентов:\n{url}',
                         None, [profile.email]):
            raise OSError('Email backend returned zero deliveries')
    except MAIL_ERRORS:
        AccountProfile.objects.filter(pk=profile.pk, newsletter_key=key).update(newsletter_requested_at=None)
        messages.error(request, 'Письмо не отправилось. Можно попробовать ещё раз.')
    else:
        messages.success(request, 'Письмо отправлено. Подтверди подписку по ссылке из письма.')


def revoke(profile):
    return AccountProfile.objects.filter(pk=profile.pk, newsletter_key=profile.newsletter_key).update(
        newsletter_confirmed_at=None, newsletter_requested_at=None, newsletter_key=uuid4(),
    )


@require_http_methods(['GET', 'POST'])
def mail_token(request, token, action):
    confirm = action == 'confirm'
    try:
        pk, key = signing.loads(token, salt=f'faculty-mail-{action}', max_age=2 * 86400 if confirm else None)
    except signing.BadSignature:
        pk, key = None, None
    profiles = AccountProfile.objects.filter(pk=pk, newsletter_key=key, role=AccountProfile.Role.APPLICANT,
                                             user__is_active=True)
    profile = (profiles.filter(newsletter_requested_at__isnull=False) if confirm else profiles).first()
    if not profile:
        return render(request, 'account/mail_token.html', {'title': 'Ссылка подписки устарела', 'invalid': True}, status=400)
    if request.method == 'POST':
        if confirm:
            AccountProfile.objects.filter(pk=profile.pk, newsletter_key=key, newsletter_confirmed_at__isnull=True).update(
                newsletter_confirmed_at=timezone.now(),
            )
        else:
            revoke(profile)
        title = 'Подписка подтверждена' if confirm else 'Подписка отключена'
        return render(request, 'account/mail_token.html', {'title': title, 'finished': True})
    title = 'Подтверждение подписки' if confirm else 'Отписка от писем'
    return render(request, 'account/mail_token.html', {'title': title, 'confirm': confirm})
