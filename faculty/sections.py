from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

from .resources import DEAN_DEPARTMENTS, DEAN_OFFICE, OFFICIAL_LINKS


SECTIONS = (
    {
        'slug': 'about',
        'label': 'О факультете',
        'title': 'О факультете',
    },
    {
        'slug': 'directions',
        'label': 'Направления',
        'title': 'Направления подготовки',
        'parent_slug': 'admissions',
        'parent_label': 'Абитуриентам',
    },
    {
        'slug': 'admissions',
        'label': 'Абитуриентам',
        'title': 'Абитуриентам',
    },
    {
        'slug': 'students',
        'label': 'Студентам',
        'title': 'Студентам',
    },
    {
        'slug': 'news',
        'label': 'Новости',
        'title': 'Новости факультета',
    },
    {
        'slug': 'dean-office',
        'label': 'Деканат',
        'title': 'Деканат',
        'parent_slug': 'about',
        'parent_label': 'О факультете',
    },
    {
        'slug': 'contacts',
        'label': 'Контакты',
        'title': 'Контакты',
    },
)


ABOUT_PAGES = {
    'history': 'История факультета',
    'departments': 'Кафедры',
    'teachers': 'Преподаватели',
    'science': 'Наука и мероприятия',
    'achievements': 'Достижения',
}
DOCUMENT_PAGES = {
    'student-documents': ('students', 'Документы для студентов', 'Студентам'),
    'admission-documents': ('admissions', 'Документы для поступления', 'Абитуриентам'),
}
SECTION_LABELS = {section['slug']: section['label'] for section in SECTIONS}
SECTION_PARENTS = {
    'dean-office': 'about', 'directions': 'admissions', 'news_detail': 'news',
    **dict.fromkeys(ABOUT_PAGES, 'about'),
    **{slug: page[0] for slug, page in DOCUMENT_PAGES.items()},
}
NAVIGATION = (
    ('about', (
        *((slug, '', label) for slug, label in ABOUT_PAGES.items()),
        ('dean-office', '', 'Деканат'),
    )),
    ('admissions', (
        ('admissions', 'admission-process', 'Поступление'),
        ('admission-documents', '', 'Документы'),
        ('directions', '', 'Направления подготовки'),
        ('admissions', 'admission-faq', 'Частые вопросы'),
    )),
    ('students', (
        ('students', 'student-schedule', 'Расписание'),
        ('student-documents', '', 'Документы'),
    )),
    ('news', ()),
    ('contacts', ()),
)


def site_navigation(request):
    match = request.resolver_match
    current = match.url_name if match else None
    parent = SECTION_PARENTS.get(current)
    navigation = [
        {
            'slug': slug, 'label': SECTION_LABELS[slug], 'children': children,
            'current': 'page' if current == slug else 'true' if parent == slug else '',
        }
        for slug, children in NAVIGATION
    ]
    routes = (
        'home', 'account', 'search', 'directions', 'about', 'admissions', 'students', 'news',
        'contacts', 'history', 'events', 'departments', 'teachers', 'dean-office', 'science',
        'achievements', 'admission-documents', 'student-documents',
    )
    urls = {name: reverse(name) for name in routes}
    urls.update(
        university=settings.UNIVERSITY_URL or 'https://rsue.ru/',
        schedule=OFFICIAL_LINKS['schedule'],
        community=OFFICIAL_LINKS['faculty_community'],
    )
    return {
        'site_navigation': navigation,
        'university_url': settings.UNIVERSITY_URL,
        'official_links': OFFICIAL_LINKS,
        'dean_office': DEAN_OFFICE,
        'dean_departments': DEAN_DEPARTMENTS,
        'react_chrome': {
            'route': current,
            'urls': urls,
            'query': request.GET.get('q', '')[:200] if current == 'search' else '',
            'navigation': [
                {
                    'label': item['label'], 'url': urls[item['slug']], 'current': item['current'],
                    'children': [
                        {
                            'label': label,
                            'url': urls[slug] + (f'#{target}' if target else ''),
                            'current': 'page' if current == slug and not target else '',
                            'dialog': target == 'admission-faq',
                        }
                        for slug, target, label in item['children']
                    ],
                }
                for item in navigation
            ],
            'images': {'logo': static('faculty/images/logo.webp')},
            'contact': {
                'deanName': DEAN_OFFICE['name'],
                'phone': DEAN_OFFICE['phone'],
                'phoneLink': f"tel:{DEAN_OFFICE['phone_link']}",
                'email': DEAN_OFFICE['email'],
                'address': DEAN_OFFICE['address'],
            },
            'year': timezone.localdate().year,
        },
    }
