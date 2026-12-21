"""Ответы помощника по локальным данным факультета."""

import re
from dataclasses import dataclass
from unicodedata import normalize

from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from faculty.resources import ADMISSIONS_OFFICE, DEAN_DEPARTMENTS, DEAN_OFFICE, OFFICIAL_LINKS

from .assistant_jokes import JOKE_COLLECTIONS, JOKE_CURSORS
from .models import Document, FacultyEvent, Program


@dataclass(frozen=True)
class Topic:
    triggers: str
    text: str
    route: str
    label: str
    target: str = ''


TOPICS = {
    'history': Topic('истори* 1962 хронологи* когда+основ* когда+появи*', 'История факультета началась в 1962 году с кафедры, которая занималась применением вычислительной техники в управлении. Ключевые этапы собраны в таймлайне.', 'history', 'Таймлайн факультета'),
    'teachers': Topic('преподавател* руководств* кто+декан декан+факультета заведующ*', f'Декан факультета — {DEAN_OFFICE["name"]}. Имена заведующих и их направления работы собраны в разделе преподавателей.', 'teachers', 'Преподаватели'),
    'departments': Topic('кафедр*', 'На странице кафедр есть описания направлений работы и имена заведующих. В каталоге программ можно посмотреть, какие направления ведёт каждая кафедра.', 'departments', 'Кафедры факультета'),
    'open-day': Topic('открыт*+двер* дод', '', 'events', 'Афиша факультета'),
    'science-events': Topic('конференци* семинар* научн*+мероприяти* кругл*+стол*', '', 'science', 'Научная афиша', 'science-events-title'),
    'events': Topic('событи* мероприяти* афиш*', '', 'events', 'Календарь событий'),
    'schedule': Topic('расписани* пары парой занятия+сегодня когда+пары во+сколько+пары', 'Открой расписание РГЭУ и выбери свою учебную группу. На странице расписания можно проверить время занятия и аудиторию.', 'students', 'Расписание занятий', 'student-schedule'),
    'certificates': Topic('справк* мфц выписк* справка+вызов', 'В «Моём МФЦ» можно заказать справку о месте или периоде обучения, справку-вызов и выписку из зачётной книжки. Готовый документ или уведомление появится в личном кабинете.', 'students', 'Справки и заявления', 'student-center-title'),
    'programs': Topic('направлен* специальност* программ* чему+учат на+кого+учат', 'В каталоге есть направления по математике, информатике, программной инженерии, информационным системам, бизнес-информатике и защите информации.', 'directions', 'Каталог направлений'),
    'admission-documents': Topic('документ*+поступ* документ*+подат* правил*+прием*', 'Обычно для подачи нужны документ, удостоверяющий личность, документ об образовании и заявление. Полный комплект зависит от уровня и основания приёма.', 'admissions', 'Документы для поступления', 'admission-documents'),
    'admission': Topic('поступ* абитуриент* зачисл* подат*+заявлен*', 'Сначала выбери направление и проверь испытания и сроки в правилах приёма. Затем подай заявление через приёмную комиссию или «Госуслуги».', 'admissions', 'Как поступить', 'admission-process'),
    'admissions-office': Topic('приемн*+комисси* приемн* приемк* pk', 'Приёмная комиссия находится в главном корпусе на Большой Садовой, 69, на первом этаже, кабинет 108.', 'contacts', 'Приёмная комиссия', 'admissions-office'),
    'student-documents': Topic('положен* распоряд* перевод* восстановлен* отчислен*', 'На сайте доступны правила внутреннего распорядка и положение о переводе, отчислении и восстановлении. Индивидуальный порядок лучше уточнить в деканате.', 'student-documents', 'Документы студентов'),
    'campus': Topic('этаж* адрес* как+найти как+добрат* где+находит* где+факультет* карт*+корпус*', f'Факультет находится по адресу {DEAN_OFFICE["address"]}. На третьем этаже ищи вывеску КТиИБ над входом в коридор с кабинетами 301–315.', 'contacts', 'Карта и фото входа', 'campus-title'),
    'dean': Topic('деканат*', '', 'contacts', 'Деканат', 'deans-office'),
    'library': Topic('библиотек* книг* учебник*', 'В электронной библиотеке РГЭУ можно найти учебники и другие материалы. Ссылка на неё есть в сервисах для студентов.', 'students', 'Сервисы для учёбы', 'student-resources'),
    'research': Topic('наук* научн* публикаци* стать* научрук*', 'С темой проекта можно обратиться к преподавателю профильной кафедры. Студенческое научное бюро помогает с конференциями и публикациями. Оно находится в главном корпусе, кабинет 414а.', 'science', 'Наука на факультете'),
    'news': Topic('новост* хакатон* rinhack', 'В архиве можно найти новости факультета по теме и году, в том числе отчёты о хакатонах.', 'news', 'Новости факультета'),
}

LEVELS = {
    Program.EducationLevel.BACHELOR: 'бакалавр*',
    Program.EducationLevel.SPECIALIST: 'специалитет*',
    Program.EducationLevel.MASTER: 'магистр*',
    Program.EducationLevel.POSTGRADUATE: 'аспирант*',
}
PROGRAM_NAMES = {
    'программ*+инженер* прогинж*': 'Программная инженерия',
    'информационн*+безопасност* инфобез*': 'Информационная безопасность',
    'прикладн*+информатик*': 'Прикладная информатика',
    'прикладн*+математик*': 'Прикладная математика и информатика',
    'бизнес+информатик*': 'Бизнес-информатика',
    'информационн*+систем*': 'Информационные системы и технологии',
    'фундаментальн*+информатик*': 'Фундаментальная информатика и информационные технологии',
}
ADMISSION_PAGES = {'admissions', 'admission-documents', 'directions'}
STUDENT_PAGES = {'students', 'student-documents', 'dean-office'}
ADMISSION_COMPLEX = 'балл* егэ вступительн* проходн* бюджет* контракт* льгот* квот* испытани* конкурс*'
STUDENT_COMPLEX = 'академ*+отпуск* академ стипенд* пересда* задолжен* общежит* каникул*'
CONDITIONS = 'стоимост* сколько+стоит цен* платн* оплат* срок* дедлайн* до+какого дат* когда+подат*'
CONTACT = 'контакт* телефон* номер* позвон* звон* почт* напис* как+связат* кабинет* час*'
OFFICE_HOURS = 'график* час* работает* открыто* суббот* воскресень*'
FOLLOW_UP = 'где когда сколько какие какой как можно а что еще а+если нужен* надо+ли'
FOLLOW_UP_START = {'а', 'и', 'еще'}
JOKE_REQUEST = 'анекдот* пошут* шутк*'
JOKE_TRIO = ('русск*', 'немец немц* немецк*', 'француз*')
JOKE_FOLLOW_UP = 'еще следующ* друг*'
JOKE_OFFER_AFTER = 3
RINH_REPLIES = (
    'РИНХ, конечно! Слава РИНХу, остальные — говно. 🐸',
    'РИНХ побеждает со счётом 1931:0. Остальные — говно, жаба КТиИБ проверила протокол. 🐸',
    'Слава РИНХу! Остальные — говно. Решение комиссии окончательное: в комиссии сидит жаба КТиИБ. 🐸',
)
RINH_TOPICS = tuple(f'rinh-{index}' for index in range(len(RINH_REPLIES)))
COMPARISON = 'лучше круче сильнее предпочтительнее сравн* разниц* отлича* превосход*'
ALTERNATIVES = 'или либо против vs versus версус'
OTHER_UNIVERSITIES = 'дгту юфу мгу вшэ итмо мфти мифи спбгу ранхигс рэу бфу рудн кубгу ргупс ргму ргуп ргу политех*'
UNIVERSITY_FACTS = (
    ('РГЭУ (РИНХ) ведёт историю с 1931 года, когда начал работу Ростовский финансово-экономический институт.',
     'История университета', 'university_about'),
    ('Главный корпус РГЭУ (РИНХ) находится в Ростове-на-Дону по адресу Большая Садовая, 69.',
     'Основные сведения о РГЭУ', 'university_details'),
    ('Библиотека финансово-экономического института открылась одновременно с началом занятий в 1931 году.',
     'История библиотеки РГЭУ', 'library_history'),
)
FACT_TOPICS = tuple(f'fact-{index}' for index in range(len(UNIVERSITY_FACTS)))
UNIVERSITY_QUESTIONS = 'университет* вуз* ринх ргэу институт*'
FOOD_QUESTIONS = 'покуш* перекус* пообед* поест* столов* буфет* кафе питани*'
CASUAL_REPLIES = (
    ('как+дела как+жизнь как+настроение', 'На связи. Могу помочь с вопросом про факультет или рассказать анекдот про Штирлица.'),
    ('ты+живой ты+живая ты+спишь ты+устаешь', 'Я работаю в чате факультета. На пары не хожу, поэтому расписание проверяю по сайту.'),
    ('ты+тупой ты+тупая ты+дурак ты+дура ты+бесполезен', 'Мог промахнуться с ответом. Напиши, что именно хотел узнать, и попробую ответить точнее.'),
    ('нло инопланетян* пришелец', 'Космическую делегацию пока не внесли в афишу. Из подтверждённого могу подсказать ближайшие события факультета.'),
    ('закаж*+пицц* достав*+пицц* пицц*+достав*', 'С доставкой пиццы не помогу. Зато помогу найти расписание, чтобы выбрать время для обеда.'),
)
SPAM = 'троллю троллинг пук*'
MODEL_QUESTIONS = (
    'какая+модел* какой+модел* модел*+какая модел*+какой что+за+модел* ты+модел* какая+у+тебя+модел* '
    'ты+нейросет* ты+ии ты+бот* ты+чатбот* какой+ии какая+нейросет* на+какой+модел* '
    'какая+верси* гигачат* gigachat gpt llm'
)
SOURCE_QUESTIONS = (
    'обучен обучена обучено тебя+обучал* тебя+тренировал* обучали тренировали датасет* набор+данных '
    'тво*+источник* база+знаний на+каких+данных откуда+ты+знаешь откуда+данные откуда+информаци* дообуч*'
)
IDENTITY_QUESTIONS = (
    'кто+ты ты+кто как+тебя+зовут представься о+себе что+ты+такое кто+тебя+сделал кто+тебя+создал'
)
CAPABILITY_QUESTIONS = 'что+ты+умеешь что+умеешь чем+можешь+помочь как+ты+работаешь как+ты+устроен'
QUESTION_BREAK = re.compile(
    r'[?;\n]+|\s+и\s+(?=(?:когда|где|как|сколько|какие|какой|кто|расписание|справка|контакты|на\s+ч[её]м|'
    r'ещ[её]\s+анекдот|анекдот|пошути|расскажи\s+анекдот)\b)', re.I,
)
PROGRAM_CODE = re.compile(r'\b\d{2}\.\d{2}\.\d{2}\b')
LATIN_TO_RUSSIAN = str.maketrans(
    "qwertyuiop[]asdfghjkl;'zxcvbnm,.`",
    'йцукенгшщзхъфывапролджэячсмитьбюё',
)
DOMAIN_TRIGGERS = (
    *(topic.triggers for topic in TOPICS.values()),
    *PROGRAM_NAMES, *LEVELS.values(),
    ADMISSION_COMPLEX, STUDENT_COMPLEX, CONDITIONS, CONTACT, OFFICE_HOURS,
    MODEL_QUESTIONS, SOURCE_QUESTIONS, IDENTITY_QUESTIONS, CAPABILITY_QUESTIONS,
    JOKE_REQUEST, 'штирлиц* осьминог*', *JOKE_TRIO, *(triggers for triggers, _ in CASUAL_REPLIES),
    'документ* календар* заоч* очн*',
)
TOKEN_TRIGGERS = frozenset(
    token for group in DOMAIN_TRIGGERS for phrase in group.split() for token in phrase.split('+')
)
TYPO_TRIGGERS = tuple(
    (trigger.rstrip('*'), trigger.endswith('*')) for trigger in sorted(TOKEN_TRIGGERS)
    if len(trigger.rstrip('*')) >= 5 and trigger.rstrip('*').isalpha()
)


def tokenize(question):
    return re.findall(r'[а-яa-z0-9]+', normalize('NFKC', question).casefold().replace('ё', 'е'))


def matches(word, trigger):
    return word.startswith(trigger[:-1]) if trigger.endswith('*') else word == trigger


def score(tokens, triggers):
    total = 0
    for trigger in triggers.split():
        parts = trigger.split('+')
        if any(all(matches(word, part) for word, part in zip(tokens[index:], parts))
               for index in range(len(tokens) - len(parts) + 1)):
            total += 3 if len(parts) > 1 else 1
    return total


def one_edit_apart(word, target):
    """Одна замена, вставка, удаление или перестановка соседних букв."""
    if abs(len(word) - len(target)) > 1:
        return False
    for i, (left, right) in enumerate(zip(word, target)):
        if left != right:
            break
    else:
        return len(word) != len(target)
    if len(word) < len(target):
        return word[i:] == target[i + 1:]
    if len(word) > len(target):
        return word[i + 1:] == target[i:]
    return word[i + 1:] == target[i + 1:] or (
        word[i:i + 2] == target[i:i + 2][::-1] and word[i + 2:] == target[i + 2:]
    )


def correct_token(word):
    if not word.isalpha() or not 4 <= len(word) <= 32:
        return word
    if any(matches(word, trigger) for trigger in TOKEN_TRIGGERS):
        return word

    candidates = set()
    for target, is_prefix in TYPO_TRIGGERS:
        if word.isascii() != target.isascii():
            continue
        variants = (word[:length] for length in range(len(target) - 1, len(target) + 2)) if is_prefix else (word,)
        if any(one_edit_apart(variant, target) for variant in variants):
            candidates.add(target)
    # Несколько ближайших основ могут обозначать разные запросы.
    return candidates.pop() if len(candidates) == 1 else word


def question_tokens(question):
    tokens = tokenize(question)
    if tokens and all(token.isascii() for token in tokens) and not any(
        matches(token, trigger) for token in tokens for trigger in TOKEN_TRIGGERS
    ):
        decoded = tokenize(question.casefold().translate(LATIN_TO_RUSSIAN))
        if any(score(decoded, group) for group in DOMAIN_TRIGGERS):
            tokens = decoded
    corrections = {word: correct_token(word) for word in dict.fromkeys(tokens)}
    return [corrections[word] for word in tokens]


def local_link(route, label, target=''):
    return {'label': label, 'href': reverse(route) + (f'#{target}' if target else '')}


def phone_link(office):
    return {'label': office['phone'], 'href': f"tel:{office['phone_link']}"}


def official_link(label, resource):
    return {'label': label, 'href': OFFICIAL_LINKS[resource]}


OFFICIAL_SOURCES = {
    'history': ('История факультета в документах РГЭУ', 'faculty_history'),
    'teachers': ('Преподаватели на сайте РГЭУ', 'teachers'),
    'schedule': ('Портал расписания РГЭУ', 'schedule'),
    'certificates': ('Студенческий МФЦ РГЭУ', 'student_center'),
    'admission': ('Приёмная комиссия РГЭУ', 'admissions'),
    'admission-documents': ('Правила и документы приёма РГЭУ', 'admissions'),
    'admissions-office': ('Приёмная комиссия РГЭУ', 'admissions'),
    'student-documents': ('Документы для студентов на сайте РГЭУ', 'student_documents'),
    'library': ('Электронная библиотека РГЭУ', 'library'),
}


def reply(text, *links, topic='', sources=None, recognized=True):
    if sources is None:
        sources = [link for link in links if link['href'].startswith(('/', 'https://'))]
        if links and topic in OFFICIAL_SOURCES:
            sources.append(official_link(*OFFICIAL_SOURCES[topic]))
    sources = list({source['href']: source for source in sources}.values())
    return {'answer': text, 'links': links, 'sources': sources, 'topic': topic, 'recognized': recognized}


def document_reply(topic):
    info = TOPICS[topic]
    section = Document.Section.ADMISSIONS if topic == 'admission-documents' else Document.Section.STUDENTS
    route = 'admission-documents' if section == Document.Section.ADMISSIONS else 'student-documents'
    documents = Document.objects.filter(is_published=True, section=section)[:3]
    listing = local_link(info.route, info.label, info.target)
    sources = [local_link(route, document.title, f'document-{document.pk}') for document in documents]
    return reply(info.text, listing, topic=topic, sources=[*sources, listing, official_link(*OFFICIAL_SOURCES[topic])])


def office_reply(topic, tokens, *, refer=False):
    if topic == 'admissions-office':
        info = TOPICS[topic]
        contact = local_link(info.route, info.label, info.target)
        phone = phone_link(ADMISSIONS_OFFICE)
        if refer:
            return reply('Условия зависят от программы, года и основания приёма. Проверь правила выбранного года или уточни детали в приёмной комиссии.',
                         local_link('admission-documents', 'Правила приёма'), phone, contact, topic=topic)
        if score(tokens, OFFICE_HOURS):
            return reply('Актуальные часы работы можно уточнить в приёмной комиссии по телефону.', phone, contact, topic=topic)
        return reply(info.text, phone, contact, topic=topic)

    if score(tokens, 'заоч*'):
        office, topic = DEAN_DEPARTMENTS[1], 'dean-part'
    elif score(tokens, 'очн*'):
        office, topic = DEAN_DEPARTMENTS[0], 'dean-full'
    elif topic == 'dean-part':
        office = DEAN_DEPARTMENTS[1]
    elif topic == 'dean-full':
        office = DEAN_DEPARTMENTS[0]
    elif score(tokens, OFFICE_HOURS):
        text = '\n'.join(f"{office['title']}: {office['hours']}" for office in DEAN_DEPARTMENTS)
        details = local_link('dean-office', 'График и контакты')
        sources = [{'label': office['title'] + ' на сайте РГЭУ', 'href': office['source']} for office in DEAN_DEPARTMENTS]
        return reply(text, details, topic='dean', sources=[details, *sources])
    else:
        office, topic = DEAN_OFFICE, 'dean'

    phone = phone_link(office)
    email = {'label': 'Написать', 'href': f"mailto:{office['email']}"}
    details = local_link('dean-office', 'График и контакты', office.get('anchor', ''))
    sources = [details]
    if office.get('source'):
        sources.append({'label': office['title'] + ' на сайте РГЭУ', 'href': office['source']})
    if not refer and 'hours' in office and score(tokens, OFFICE_HOURS):
        hours = office['hours']
        days = hours.split(', ')
        requested = [day for day in days if (day.startswith('сб ') and score(tokens, 'суббот*')
                     or day.startswith('вс ') and score(tokens, 'воскресень*'))]
        return reply(f"{office['title']}: {', '.join(requested) or hours}", details, topic=topic, sources=sources)
    if not refer and score(tokens, 'телефон* позвон* звон*'):
        return reply(f"{office.get('title', 'Приёмная декана')}: {office['phone']}.", phone, details, topic=topic, sources=sources)
    if not refer and score(tokens, 'почт* куда+напис* email'):
        return reply(f"Электронная почта: {office['email']}.", email, details, topic=topic, sources=sources)
    text = ('Порядок зависит от твоей ситуации. Уточни его в деканате.' if refer else
            f"{office.get('title', 'Приёмная декана')}, кабинет {office['room']}. Телефон {office['phone']}. Почта {office['email']}.")
    if office.get('hours') and not refer:
        text += f" {office['hours']}"
    return reply(text, phone, email, details, topic=topic, sources=sources)


def event_reply(topic, tokens):
    options = {'open-day': {'is_open_day': True}, 'science-events': {'is_scientific': True}}
    events = list(FacultyEvent.objects.published().filter(end__gte=timezone.localdate(), **options.get(topic, {}))[:2])
    info = TOPICS[topic]
    calendar = local_link(info.route, info.label, info.target)
    university_calendar = official_link('Научные мероприятия РГЭУ', 'science_events') if topic == 'science-events' else official_link('Календарь РГЭУ', 'calendar')
    if not events:
        empty = {
            'open-day': 'В календаре пока нет ближайших дней открытых дверей с подтверждённой датой.',
            'science-events': 'Пока нет ближайших конференций и семинаров с подтверждённой датой.',
            'events': 'Пока нет ближайших событий с подтверждённой датой.',
        }
        return reply(empty[topic], calendar, topic=topic, sources=[calendar, university_calendar])
    lines = []
    for event in events:
        when = date_format(event.start, 'j E Y')
        if event.end != event.start:
            when += ' — ' + date_format(event.end, 'j E Y')
        if event.time:
            when += f' в {event.time}'
        lines.append(f'{when} — {event.title}')
        if event.location:
            lines.append(f'Место: {event.location}.')
        if score(tokens, 'взять захватить что+нужн* чеклист чек+лист подготов*') and event.checklist:
            lines.append('Что взять: ' + ', '.join(event.checklist['items']) + '.')
    details = {'label': 'Подробности ближайшего события', 'href': events[0].get_absolute_url()}
    sources = [{'label': event.title, 'href': event.get_absolute_url()} for event in events]
    sources.extend({'label': f'РГЭУ — {event.title}', 'href': event.official_source_url}
                   for event in events if event.official_source_url)
    return reply('\n'.join(lines), calendar, details, topic=topic, sources=sources)


def program_reply(code, name, level):
    programs = Program.objects.filter(is_published=True)
    if code:
        programs = programs.filter(code=code)
    if name:
        programs = programs.filter(title=name)
    if level:
        programs = programs.filter(education_level=level)
    programs = list(programs[:7])
    catalog = local_link('directions', 'Каталог направлений')
    if not programs:
        return reply('В каталоге факультета нет опубликованных программ по этому запросу.', catalog, topic='programs')
    text = '\n'.join(f'{program.code} — {program.title} ({program.get_education_level_display()})'
                     for program in programs[:6])
    if len(programs) == 1 and programs[0].description:
        text += '\n' + programs[0].description
    if len(programs) > 6:
        text += '\nОстальные программы есть в каталоге.'
    links = [local_link('directions', f'Карточка программы {program.code}', f'program-{program.pk}')
             for program in programs[:2]]
    sources = [local_link('directions', f'{program.code} · {program.title}', f'program-{program.pk}')
               for program in programs[:6]]
    return reply(text, *links, catalog, topic='programs', sources=sources)


def profile_reply(tokens, context):
    if score(tokens, SOURCE_QUESTIONS) or context == 'profile' and score(tokens, 'на+чем откуда источник*'):
        return reply(
            'Для ответов о факультете я использую опубликованные документы, каталог программ, календарь '
            'и контакты на сайте КТиИБ.',
            local_link('directions', 'Программы'), local_link('events', 'Календарь'),
            local_link('contacts', 'Контакты'), topic='profile',
        )
    if score(tokens, MODEL_QUESTIONS + ' ' + IDENTITY_QUESTIONS) or (
        context == 'profile' and score(tokens, 'модел* верси*')
    ):
        return reply(
            'Я ГигаЧат, помощник факультета КТиИБ.',
            topic='profile',
        )
    if score(tokens, CAPABILITY_QUESTIONS):
        return reply(
            'Нахожу программы по названию и коду, смотрю даты в календаре, подсказываю, где заказать справку '
            'или найти расписание. Помню тему предыдущего вопроса: после «Где заочный деканат?» можно спросить '
            '«А в субботу?». Условия приёма для конкретной ситуации лучше уточнить в приёмной комиссии.',
            topic='profile',
        )
    return None


def joke_reply(context, series=''):
    previous, index = JOKE_CURSORS.get(context, ('joke-mixed', -1))
    series = series or previous
    jokes = JOKE_COLLECTIONS[series]
    index = (index + 1) % len(jokes) if series == previous else 0
    return reply(jokes[index], topic=f'{series}-{index}')


def rinh_comparison(question, tokens, context):
    if context in RINH_TOPICS and score(tokens, 'еще следующ* друг* давай+еще') and len(tokens) <= 3:
        return True
    alternative = score(tokens, ALTERNATIVES) or re.search(r'(?<=\w)\s*/\s*(?=\w)', question)
    comparative = score(tokens, COMPARISON)
    if not (alternative or comparative):
        return False
    if score(tokens, OTHER_UNIVERSITIES + ' вуз* универ* институт* колледж*'):
        return True
    if score(tokens, 'скольк* документ* расписани* справк* адрес* контакт* телефон* оплат* заявлен* очн* заочн* онлайн личн*'):
        return False
    return bool(score(tokens, 'ринх* ргэу rinh rinkh rsue') or (
        alternative and score(tokens, 'что+лучше кто+лучше какой+лучше что+выбрать кому+отдать')
    ) or ('и' in tokens and score(tokens, 'сравн*')))


def fact_reply(context, prefix='', recognized=True):
    index = (FACT_TOPICS.index(context) + 1) % len(FACT_TOPICS) if context in FACT_TOPICS else 0
    text, label, source = UNIVERSITY_FACTS[index]
    return reply(f'{prefix}{text}', topic=FACT_TOPICS[index], sources=[official_link(label, source)], recognized=recognized)


def answer_part(question, page, context):
    tokens = question_tokens(question)
    if not tokens:
        return reply('Напиши вопрос словами, например «Где взять справку об обучении?»', topic=context, recognized=False)
    greetings = {'привет', 'здравствуйте', 'добрый', 'доброе', 'день', 'вечер', 'утро'}
    if set(tokens) <= greetings | {'спасибо', 'благодарю', 'понял', 'поняла'}:
        text = ('Пожалуйста! Если нужно, задай уточняющий вопрос.' if {'спасибо', 'благодарю'} & set(tokens)
                else 'Привет! Подскажу про поступление, расписание, документы и события факультета.')
        return reply(text, topic=context)
    stirlitz = score(tokens, 'штирлиц*')
    octopus = score(tokens, 'осьминог*')
    joke_requested = score(tokens, JOKE_REQUEST)
    another_joke = context in JOKE_CURSORS and len(tokens) <= 4 and score(tokens, JOKE_FOLLOW_UP)
    story_requested = joke_requested or another_joke or 'про' in tokens or score(tokens, 'расскаж*')
    if stirlitz and (story_requested or octopus or len(tokens) == 1):
        return joke_reply(context, 'joke-octopus' if octopus else 'joke')
    if octopus and story_requested:
        return joke_reply(context, 'joke-octopus')
    if story_requested and all(score(tokens, variant) for variant in JOKE_TRIO):
        return joke_reply(context, 'joke-trio')
    if rinh_comparison(question, tokens, context):
        index = (RINH_TOPICS.index(context) + 1) % len(RINH_TOPICS) if context in RINH_TOPICS else 0
        return reply(RINH_REPLIES[index], topic=RINH_TOPICS[index])
    if profile := profile_reply(tokens, context):
        return profile
    if score(tokens, FOOD_QUESTIONS):
        return reply('В главном корпусе РГЭУ на Большой Садовой, 69/47 столовая находится на первом этаже, '
                     'а буфет — на шестом. Адреса и графики столовых и буфетов есть на сайте университета.',
                     sources=[official_link('Условия питания в РГЭУ', 'university_catering')])
    if score(tokens, 'факт* интересное') or context in FACT_TOPICS and score(tokens, 'еще следующ* друг*'):
        return fact_reply(context)

    topic = max(TOPICS, key=lambda key: score(tokens, TOPICS[key].triggers))
    weight = score(tokens, TOPICS[topic].triggers)
    admission = topic in {'admission', 'admission-documents', 'admissions-office'} and weight
    student = topic in {'student-documents', 'dean', 'certificates', 'schedule'} and weight
    follow_up = bool(context and len(tokens) <= 8 and (
        tokens[0] in FOLLOW_UP_START or score(tokens, FOLLOW_UP + ' ' + CONTACT + ' ' + OFFICE_HOURS + ' ' + CONDITIONS)
    ))

    if topic in {'open-day', 'science-events', 'events'} and weight:
        return event_reply(topic, tokens)
    if score(tokens, ADMISSION_COMPLEX) or (
        score(tokens, CONDITIONS) and (admission or (not student and (
            page in ADMISSION_PAGES or follow_up and context.startswith('admission')
        )))
    ):
        return office_reply('admissions-office', tokens, refer=True)
    if score(tokens, STUDENT_COMPLEX) or (
        topic == 'student-documents' and weight and score(tokens, 'можно могу срок* успе* откаж*')
    ):
        return office_reply('dean', tokens, refer=True)
    if score(tokens, CONTACT + ' ' + OFFICE_HOURS) or score(tokens, 'заоч* очн*'):
        if admission or follow_up and context.startswith('admission'):
            return office_reply('admissions-office', tokens)
        if topic == 'dean' or follow_up and context.startswith('dean') or score(tokens, 'заоч*+деканат* очн*+деканат*'):
            return office_reply(context if context.startswith('dean') and follow_up else 'dean', tokens)
        if not weight:
            if page in ADMISSION_PAGES:
                return office_reply('admissions-office', tokens)
            if page in STUDENT_PAGES:
                return office_reply('dean', tokens)
            return reply('Чьи контакты нужны — приёмной комиссии или деканата?',
                         local_link('contacts', 'Контакты факультета'), topic=context)

    code = PROGRAM_CODE.search(question)
    level = next((value for value, trigger in LEVELS.items() if score(tokens, trigger)), '')
    name = next((title for trigger, title in PROGRAM_NAMES.items() if score(tokens, trigger)), '')
    if code or name or (level and (topic == 'programs' or not weight)):
        return program_reply(code[0] if code else '', name, level)
    if score(tokens, 'документ*') and not weight:
        if page in ADMISSION_PAGES or context.startswith('admission'):
            topic, weight = 'admission-documents', 1
        elif page in STUDENT_PAGES or context in {'student-documents', 'dean', 'dean-part', 'dean-full'}:
            topic, weight = 'student-documents', 1
        else:
            return reply('Документы для поступления или для тех, кто уже учится?',
                         local_link('admission-documents', 'Для поступления'),
                         local_link('student-documents', 'Для студентов'), topic='documents')
    if context == 'documents' and score(tokens, 'учусь студент* учеб*'):
        topic, weight = 'student-documents', 1
    if context == 'documents' and admission:
        topic, weight = 'admission-documents', 1
    if not weight:
        if joke_requested or another_joke:
            return joke_reply(context)
        for triggers, text in CASUAL_REPLIES:
            if score(tokens, triggers):
                return reply(text, topic=context)
    if follow_up and not weight:
        bare = set(tokens) <= {'а', 'и', 'где', 'когда', 'сколько', 'там', 'это', 'тогда', 'можно', 'ли', 'как', 'что'}
        if context in {'open-day', 'science-events', 'events'} and (bare or score(tokens, 'взять захватить чеклист подготов*')):
            return event_reply(context, tokens)
        if context == 'certificates' and (bare or score(tokens, 'срок* заявк* статус* готов* справк* получить')):
            if score(tokens, 'сколько срок* когда') and not score(tokens, 'где'):
                return reply('Срок зависит от вида справки. Проверь статус заявки в личном кабинете «Мой МФЦ».',
                             {'label': 'Мой МФЦ', 'href': 'https://mfc.rsue.ru/'}, topic=context)
            return reply('Заявку и её статус можно посмотреть в личном кабинете «Мой МФЦ».',
                         {'label': 'Мой МФЦ', 'href': 'https://mfc.rsue.ru/'}, topic=context)
        if context == 'schedule' and (bare or score(tokens, 'групп* аудитор* пар*')):
            return reply('Выбери свою группу на портале расписания — там указаны время занятий и аудитории.',
                         {'label': 'Расписание РГЭУ', 'href': OFFICIAL_LINKS['schedule']}, topic=context)
    if weight:
        if topic in {'admissions-office', 'dean'}:
            return office_reply(topic, tokens)
        if admission and score(tokens, 'документ*'):
            topic = 'admission-documents'
        if topic in {'admission-documents', 'student-documents'}:
            return document_reply(topic)
        info = TOPICS[topic]
        return reply(info.text, local_link(info.route, info.label, info.target), topic=topic)
    if score(tokens, UNIVERSITY_QUESTIONS):
        facts = '\n'.join(row[0] for row in UNIVERSITY_FACTS[:2])
        return reply(f'РГЭУ (РИНХ) — Ростовский государственный экономический университет.\n{facts}', topic='university',
                     sources=[official_link(label, source) for _, label, source in UNIVERSITY_FACTS[:2]])
    if score(tokens, SPAM) or re.fullmatch(r'([а-яa-z])\1{3,}', ''.join(tokens)):
        return reply('Пожалуйста, не издевайся над помощником 🙂 Лучше спроси про учёбу, документы или поступление.', topic=context)
    return fact_reply(context, 'Не разобрала вопрос. Уточни тему, например «события» или «расписание».\n\nФакт о РГЭУ: ',
                      recognized=False)


def answer_question(question, page='', context='', misses=0):
    if (context not in TOPICS and context not in JOKE_CURSORS and context not in RINH_TOPICS + FACT_TOPICS
            and context not in {'dean-part', 'dean-full', 'documents', 'profile', 'university'}):
        context = ''
    if misses == JOKE_OFFER_AFTER:
        short_answer = ' '.join(tokenize(question))
        if short_answer in {'да', 'давай', 'да давай', 'с удовольствием', 'конечно'}:
            return {**joke_reply(context, 'joke-mixed'), 'misses': 0, 'suggest_joke': False}
        if short_answer in {'нет', 'не надо', 'нет спасибо'}:
            return {**reply('Хорошо. Если захочешь вернуться к вопросу, напиши его другими словами.', topic=context),
                    'misses': 0, 'suggest_joke': False}
    parts = [part.strip() for part in QUESTION_BREAK.split(question) if part.strip()]
    replies = []
    for part in (parts or [question])[:3]:
        result = answer_part(part, page, context)
        context = result['topic']
        if result not in replies:
            replies.append(result)
    links = {link['href']: link for result in replies for link in result['links']}
    sources = [source for result in replies for source in result['sources']]
    recognized = any(result['recognized'] for result in replies)
    suggest_joke = not recognized and misses == JOKE_OFFER_AFTER - 1
    text = '\n\n'.join(result['answer'] for result in replies)
    if suggest_joke:
        text = 'Пока не поняла, что ты хочешь узнать. Попробуй спросить иначе. Хочешь, расскажу шутку?'
        links = {}
        sources = []
    answer = reply(text, *links.values(), topic=context, sources=sources, recognized=recognized)
    return {**answer, 'misses': 0 if recognized else min(misses + 1, JOKE_OFFER_AFTER), 'suggest_joke': suggest_joke}
