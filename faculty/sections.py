from django.conf import settings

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


SECTION_LABELS = {section['slug']: section['label'] for section in SECTIONS}
SECTION_PARENTS = {'dean-office': 'about', 'directions': 'admissions', 'news_detail': 'news'}
NAVIGATION = (
    ('about', (
        ('about', 'leadership', 'Руководство'),
        ('about', 'departments-title', 'Кафедры'),
        ('about', 'teachers', 'Преподаватели'),
        ('about', 'science', 'Наука и мероприятия'),
        ('dean-office', '', 'Деканат'),
    )),
    ('admissions', (
        ('admissions', 'admission-process', 'Поступление'),
        ('admissions', 'admission-documents', 'Документы'),
        ('directions', '', 'Направления подготовки'),
        ('admissions', 'admission-faq', 'Частые вопросы'),
    )),
    ('students', (
        ('students', 'student-schedule', 'Расписание'),
        ('students', 'student-documents', 'Документы'),
        ('students', 'student-resources', 'Полезные ресурсы'),
    )),
    ('news', ()),
    ('contacts', ()),
)


def site_navigation(request):
    match = request.resolver_match
    current = match.url_name if match else None
    parent = SECTION_PARENTS.get(current)
    return {
        'site_navigation': [
            {
                'slug': slug,
                'label': SECTION_LABELS[slug],
                'children': children,
                'current': 'page' if current == slug else 'true' if parent == slug else '',
            }
            for slug, children in NAVIGATION
        ],
        'university_url': settings.UNIVERSITY_URL,
        'official_links': OFFICIAL_LINKS,
        'dean_office': DEAN_OFFICE,
        'dean_departments': DEAN_DEPARTMENTS,
    }
