import hashlib
import json

from django.db.models import Q
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone

from .models import Document, FacultyEvent, FacultyUpdate, NewsPost, UpdateTopic


def record_update(topic, obj, relation, using, *details):
    fingerprint = hashlib.sha256(
        json.dumps((topic, obj.pk, *details), default=str).encode('utf-8')
    ).hexdigest()
    return FacultyUpdate.objects.using(using).get_or_create(
        fingerprint=fingerprint,
        defaults={'topic': topic, 'title': obj.title, relation: obj},
    )


@receiver(post_save, sender=FacultyEvent)
def publish_event_update(sender, instance, using, raw, **kwargs):
    if raw or instance.status != FacultyEvent.Status.PUBLISHED or instance.end < timezone.localdate():
        return
    details = (instance.title, instance.start, instance.end, instance.time)
    if instance.is_open_day:
        record_update(UpdateTopic.OPEN_DAYS, instance, 'event', using, *details)
    if instance.is_scientific:
        record_update(UpdateTopic.SCIENCE, instance, 'event', using, *details)


@receiver(post_save, sender=Document)
def publish_document_update(sender, instance, using, raw, **kwargs):
    if not raw and instance.is_published:
        record_update(UpdateTopic.DOCUMENTS, instance, 'document', using, instance.file.name, instance.title)


@receiver(post_save, sender=NewsPost)
def publish_news_update(sender, instance, using, raw, **kwargs):
    if not raw and instance.status == NewsPost.Status.PUBLISHED:
        record_update(UpdateTopic.NEWS, instance, 'news', using)


def subscription_feed(subscriptions):
    matches = Q(pk__in=[])
    for subscription in subscriptions:
        matches |= Q(topic=subscription.topic, created_at__gte=subscription.started_at)
    today = timezone.localdate()
    updates = FacultyUpdate.objects.filter(matches).filter(
        Q(news__status=NewsPost.Status.PUBLISHED)
        | Q(document__is_published=True)
        | Q(topic=UpdateTopic.OPEN_DAYS, event__is_open_day=True, event__end__gte=today, event__status=FacultyEvent.Status.PUBLISHED)
        | Q(topic=UpdateTopic.SCIENCE, event__is_scientific=True, event__end__gte=today, event__status=FacultyEvent.Status.PUBLISHED)
    ).select_related('event', 'document', 'news')
    for update in updates[:30]:
        if update.event:
            item = update.event
            url = item.get_absolute_url()
        elif update.document:
            item = update.document
            route = 'admission-documents' if item.section == Document.Section.ADMISSIONS else 'student-documents'
            url = f"{reverse(route)}#document-{item.pk}"
        else:
            item = update.news
            url = reverse('news_detail', args=(item.pk,))
        yield {'title': item.title, 'topic': update.get_topic_display(), 'date': update.created_at, 'url': url}
