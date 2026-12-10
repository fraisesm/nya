from smtplib import SMTPException
from urllib.parse import urljoin

from django.core import signing
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from .models import AccountProfile, ApplicantCampaign, CampaignDelivery


MAIL_ERRORS = (OSError, SMTPException, ValueError)


def subscriber_profiles():
    return AccountProfile.objects.filter(
        role=AccountProfile.Role.APPLICANT, user__is_active=True, newsletter_confirmed_at__isnull=False,
    )


def subscription_path(profile, action):
    token = signing.dumps([profile.pk, str(profile.newsletter_key)], salt=f'faculty-mail-{action}')
    return reverse(f'applicant-mail-{action}', kwargs={'token': token})


@transaction.atomic
def queue_campaign(campaign):
    now = timezone.now()
    if not ApplicantCampaign.objects.filter(pk=campaign.pk, queued_at__isnull=True).update(queued_at=now):
        return None
    recipients = subscriber_profiles().values_list('pk', 'email', 'newsletter_key')
    deliveries = [CampaignDelivery(campaign=campaign, profile_id=pk, email=email, subscription_key=key)
                  for pk, email, key in recipients]
    if not deliveries:
        ApplicantCampaign.objects.filter(pk=campaign.pk).update(queued_at=None)
        return 0
    CampaignDelivery.objects.bulk_create(deliveries, batch_size=500)
    return len(deliveries)


def deliver_campaigns(base_url, limit):
    status = CampaignDelivery.Status
    pending = list(CampaignDelivery.objects.filter(status=status.PENDING).select_related('campaign').order_by('pk')[:limit])
    counts = {status.SENT: 0, status.FAILED: 0, status.SKIPPED: 0}
    for delivery in pending:
        row = CampaignDelivery.objects.filter(pk=delivery.pk)
        if not row.filter(status=status.PENDING).update(status=status.SENDING, updated_at=timezone.now()):
            continue
        profile = subscriber_profiles().filter(
            pk=delivery.profile_id, email=delivery.email, newsletter_key=delivery.subscription_key,
        ).first()
        outcome = status.SKIPPED
        if profile:
            unsubscribe = urljoin(base_url, subscription_path(profile, 'unsubscribe'))
            body = f'{delivery.campaign.body}\n\nОтписаться от писем КТиИБ: {unsubscribe}'
            try:
                outcome = status.SENT if send_mail(delivery.campaign.subject, body, None, [delivery.email]) else status.FAILED
            except MAIL_ERRORS:
                outcome = status.FAILED
        row.update(status=outcome, updated_at=timezone.now())
        counts[outcome] += 1
    return counts
