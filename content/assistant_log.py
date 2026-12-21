import logging
import re
import unicodedata
from collections import Counter

from django.db import DatabaseError
from django.db.models import F
from django.utils import timezone

from .assistant import tokenize
from .models import AssistantQuestion


logger = logging.getLogger(__name__)
PERSONAL_DETAILS = re.compile(
    r'https?://\S+|www\.\S+|[\w.+-]+@[\w.-]+\.[\w-]+|(?<!\w)@[\w.]+|'
    r'(?<!\d)(?:\+?\d[\s().-]*){7,}\d?(?!\d)',
    re.IGNORECASE,
)
QUESTION_WORDS = frozenset(
    'будет бывают вот где для если есть еще или как какая какие какой когда кого кому куда '
    'меня мне мог могу может можешь можно надо найти нас наш наши нужно она они оно '
    'пожалуйста получить посмотреть почему при про раз расскажи скажи сколько скоро '
    'так такой там тебе тебя того тоже уже узнать хочу чем чему эти это этой этот'.split()
)


def record_question(question, topic, recognized=True):
    normalized = unicodedata.normalize('NFKC', question).casefold().replace('ё', 'е')
    normalized = PERSONAL_DETAILS.sub(' ', normalized)
    normalized = ' '.join(normalized.split()).strip(' .,!?;:—–')
    if not any(char.isalpha() for char in normalized):
        return
    topic = topic or 'unknown'
    unanswered = int(not recognized)
    try:
        entry, created = AssistantQuestion.objects.get_or_create(
            question=normalized[:400], defaults={'topic': topic, 'unanswered_count': unanswered},
        )
        if not created:
            AssistantQuestion.objects.filter(pk=entry.pk).update(
                count=F('count') + 1, unanswered_count=F('unanswered_count') + unanswered,
                last_asked=timezone.now(), topic=topic,
            )
    except DatabaseError:
        logger.warning('Не удалось записать статистику помощника.', exc_info=True)


def unanswered_suggestions():
    popular = list(AssistantQuestion.objects.filter(unanswered_count__gt=0)
                   .order_by('-unanswered_count', '-last_asked', 'pk')
                   .values_list('question', 'unanswered_count')[:250])
    keywords = Counter()
    for question, count in popular:
        words = set(tokenize(question)) - QUESTION_WORDS
        for word in words:
            if len(word) >= 3 and word.isalpha():
                keywords[word] += count
    return {
        'suggested_questions': popular[:8],
        'suggested_keywords': sorted(keywords.items(), key=lambda item: (-item[1], item[0]))[:12],
    }
