from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from faculty.resources import DEAN_OFFICE, OFFICIAL_LINKS
from faculty.sections import NAVIGATION, SECTION_LABELS


def featured_news(post):
    published_at = timezone.localtime(post.published_at)
    return {
        'url': reverse('news_detail', args=(post.pk,)),
        'title': post.title,
        'summary': post.display_summary,
        'category': post.category.name if post.category else '',
        'photo': post.photo.url if post.photo else '',
        'photoAlt': post.photo_alt,
        'date': date_format(published_at, 'j E Y'),
        'dateTime': published_at.date().isoformat(),
    }


def event_details(event, *, past=False):
    has_range = event.start != event.end
    show_start_year = past and (not has_range or event.start.year != event.end.year)
    return {
        'id': event.pk,
        'url': event.get_absolute_url(),
        'title': event.preview_title,
        'start': date_format(event.start, 'j E Y' if show_start_year else 'j E'),
        'startDateTime': event.start.isoformat(),
        'end': date_format(event.end, 'j E Y' if past else 'j E') if has_range else '',
        'endDateTime': event.end.isoformat(),
        'past': past,
        'openDay': event.is_open_day,
        'checklist': event.checklist,
    }


def home_data(post, upcoming_events, past_events):
    route_names = (
        'home', 'account', 'search', 'directions', 'about', 'admissions', 'students', 'news',
        'contacts', 'history', 'events', 'departments', 'teachers', 'dean-office', 'science',
        'achievements', 'admission-documents', 'student-documents',
    )
    urls = {name: reverse(name) for name in route_names}
    urls.update(
        university=settings.UNIVERSITY_URL or 'https://rsue.ru/',
        schedule=OFFICIAL_LINKS['schedule'],
        community=OFFICIAL_LINKS['faculty_community'],
    )
    return {
        'urls': urls,
        'navigation': [
            {'label': SECTION_LABELS[slug], 'url': urls[slug]}
            for slug, _ in NAVIGATION
        ],
        'images': {
            'logo': static('faculty/images/logo.webp'),
            'dean': static('faculty/images/tishchenko.webp'),
            'newsFallback': static('faculty/images/faculty-visit.jpg'),
        },
        'contact': {
            'deanName': DEAN_OFFICE['name'],
            'phone': DEAN_OFFICE['phone'],
            'phoneLink': f"tel:{DEAN_OFFICE['phone_link']}",
            'email': DEAN_OFFICE['email'],
            'address': DEAN_OFFICE['address'],
        },
        'featured': featured_news(post) if post else None,
        'events': [
            *(event_details(event) for event in upcoming_events),
            *(event_details(event, past=True) for event in past_events),
        ],
        'year': timezone.localdate().year,
    }
