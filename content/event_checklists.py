from django.db import models


class EventKind(models.TextChoices):
    OPEN_DAY = 'open_day', 'День открытых дверей'
    CONFERENCE = 'conference', 'Конференция или лекция'
    HACKATHON = 'hackathon', 'Хакатон'
    WORKSHOP = 'workshop', 'Мастер-класс или практикум'
    OLYMPIAD = 'olympiad', 'Олимпиада'
    DEFENSE = 'defense', 'Защита проекта'
    CULTURAL = 'cultural', 'Культурное событие'
    OTHER = 'other', 'Другое событие'

    __empty__ = 'Определять по названию'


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


def classify_event(event):
    if event.kind:
        return EventKind(event.kind)
    title = event.title.casefold()
    if event.is_open_day or 'открытых дверей' in title:
        return EventKind.OPEN_DAY
    if any(word in title for word in ('квн', 'концерт', 'спектакл')):
        return EventKind.CULTURAL
    if any(word in title for word in ('защита проект', 'защита выпускных')):
        return EventKind.DEFENSE
    if 'хакатон' in title:
        return EventKind.HACKATHON
    if any(word in title for word in ('мастер-класс', 'мастер‑класс', 'практикум')):
        return EventKind.WORKSHOP
    if 'олимпиад' in title:
        return EventKind.OLYMPIAD
    if event.is_scientific or any(word in title for word in ('конференци', 'семинар', 'симпозиум', 'лекци', 'вебинар')):
        return EventKind.CONFERENCE
    return EventKind.OTHER


def attendance_checklist(event):
    kind = event.event_kind
    if event.is_past or kind not in CHECKLISTS:
        return None
    title = event.title.casefold()
    online = event.format == 'online' or (not event.format and 'очно' not in title and
                                         any(word in title for word in ('онлайн', 'вебинар', 'дистанционно')))
    items = ONLINE_CHECKLISTS[kind] if online else CHECKLISTS[kind]
    return {'label': kind.label, 'items': items}
