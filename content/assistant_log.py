import logging
import re
import unicodedata

from django.db import DatabaseError
from django.db.models import F
from django.utils import timezone

from .models import AssistantQuestion


logger = logging.getLogger(__name__)
PERSONAL_DETAILS = re.compile(
    r'https?://\S+|www\.\S+|[\w.+-]+@[\w.-]+\.[\w-]+|(?<!\w)@[\w.]+|'
    r'(?<!\d)(?:\+?\d[\s().-]*){7,}\d?(?!\d)',
    re.IGNORECASE,
)


def record_question(question, topic):
    normalized = unicodedata.normalize('NFKC', question).casefold().replace('ё', 'е')
    normalized = PERSONAL_DETAILS.sub(' ', normalized)
    normalized = ' '.join(normalized.split()).strip(' .,!?;:—–')
    if not any(char.isalpha() for char in normalized):
        return
    topic = topic or 'unknown'
    try:
        entry, created = AssistantQuestion.objects.get_or_create(
            question=normalized[:400], defaults={'topic': topic},
        )
        if not created:
            AssistantQuestion.objects.filter(pk=entry.pk).update(
                count=F('count') + 1, last_asked=timezone.now(), topic=topic,
            )
    except DatabaseError:
        logger.warning('Не удалось записать статистику помощника.', exc_info=True)
