import re

from django.db import models


class EventKind(models.TextChoices):
    OPEN_DAY = 'open_day', 'День открытых дверей'
    CONFERENCE = 'conference', 'Конференция'
    LECTURE = 'lecture', 'Лекция'
    SEMINAR = 'seminar', 'Семинар'
    WEBINAR = 'webinar', 'Вебинар'
    FORUM = 'forum', 'Форум'
    SYMPOSIUM = 'symposium', 'Симпозиум'
    ROUND_TABLE = 'round_table', 'Круглый стол'
    HACKATHON = 'hackathon', 'Хакатон'
    WORKSHOP = 'workshop', 'Мастер-класс'
    PRACTICUM = 'practicum', 'Практикум'
    OLYMPIAD = 'olympiad', 'Олимпиада'
    DEFENSE = 'defense', 'Защита проекта'
    CULTURAL = 'cultural', 'Культурное событие'
    OTHER = 'other', 'Другое событие'

    __empty__ = 'Определять по названию и описанию'


CHECKLISTS = {
    EventKind.OPEN_DAY: (
        'Паспорт — показать на входе, если потребуется',
        'Блокнот и ручка',
        'Вопросы о поступлении и выбранных направлениях',
    ),
    EventKind.HACKATHON: (
        'Ноутбук и зарядное устройство',
        'Доступ к репозиторию и рабочим аккаунтам команды',
        'Подтверждение регистрации команды, если его прислали',
    ),
    EventKind.WORKSHOP: (
        'Материалы и файлы из задания организаторов',
        'Ноутбук и зарядка, если они указаны в анонсе',
        'Доступ к программам, которые понадобятся на занятии',
    ),
    EventKind.OLYMPIAD: (
        'Подтверждение регистрации, если его прислали',
        'Документ для регистрации, если он указан в правилах',
        'Письменные принадлежности и материалы, разрешённые организаторами',
    ),
    EventKind.DEFENSE: (
        'Презентация в PDF и резервная копия',
        'Файлы проекта и рабочий пример для демонстрации',
        'Ноутбук и переходник, если выступаете со своего устройства',
    ),
}

ONLINE_CHECKLISTS = {
    EventKind.OPEN_DAY: ('Ссылка на встречу', 'Вопросы о поступлении и выбранных направлениях'),
    EventKind.HACKATHON: ('Доступ к платформе, репозиторию и рабочим аккаунтам команды', 'Ноутбук и зарядное устройство'),
    EventKind.WORKSHOP: ('Ссылка на занятие', 'Файлы задания и доступ к нужным программам'),
    EventKind.OLYMPIAD: ('Данные для входа на площадку олимпиады', 'Материалы, разрешённые правилами'),
    EventKind.DEFENSE: ('Ссылка на защиту', 'Презентация и файлы проекта для демонстрации экрана'),
}


KIND_PATTERNS = (
    (EventKind.OPEN_DAY, r'\b(?:день|дня|дне|дню|дни)\s+открытых\s+дверей\b|\bдод\b'),
    (EventKind.CULTURAL, r'\b(?:квн\b|концерт\w*|спектакл\w*)'),
    (EventKind.DEFENSE, r'\bзащит\w*\s+(?:проект\w*|выпускн\w*|диплом\w*)'),
    (EventKind.HACKATHON, r'\bхакатон\w*|\brinhack\b'),
    (EventKind.WORKSHOP, r'\bмастер[\s\-‑–]+класс\w*'),
    (EventKind.PRACTICUM, r'\bпрактикум\w*'),
    (EventKind.OLYMPIAD, r'\bолимпиад\w*'),
    (EventKind.CONFERENCE, r'\bконференци\w*'),
    (EventKind.LECTURE, r'\bлекци\w*'),
    (EventKind.SEMINAR, r'\bсеминар\w*'),
    (EventKind.WEBINAR, r'\bвебинар\w*'),
    (EventKind.FORUM, r'\bфорум\w*'),
    (EventKind.SYMPOSIUM, r'\bсимпозиум\w*'),
    (EventKind.ROUND_TABLE, r'\bкругл\w*\s+стол\w*'),
)


def detect_kind(text):
    matches = [(match.start(), kind) for kind, pattern in KIND_PATTERNS
               if (match := re.search(pattern, text, re.IGNORECASE))]
    return min(matches, key=lambda item: item[0])[1] if matches else None


def classify_event(event):
    if event.kind:
        return EventKind(event.kind)
    title_kind = detect_kind(event.title)
    if title_kind:
        return title_kind
    if event.is_open_day:
        return EventKind.OPEN_DAY
    lead = re.split(r'(?<=[.!?])\s+|\n\s*\n', event.description.strip(), maxsplit=1)[0][:350]
    return detect_kind(lead) or EventKind.OTHER


def attendance_checklist(event):
    kind = event.event_kind
    checklist_kind = EventKind.WORKSHOP if kind == EventKind.PRACTICUM else kind
    if event.is_past or checklist_kind not in CHECKLISTS:
        return None
    title = event.title.casefold()
    online = event.format == 'online' or (not event.format and 'очно' not in title and
                                         any(word in title for word in ('онлайн', 'вебинар', 'дистанционно')))
    items = ONLINE_CHECKLISTS[checklist_kind] if online else CHECKLISTS[checklist_kind]
    return {'label': kind.label, 'items': items}
