from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from faculty.resources import DEAN_OFFICE


PORTRAITS = (
    ('tishchenko', DEAN_OFFICE['name'], 'Декан факультета КТиИБ', 'dean-office'),
    ('shcherbakov', 'Сергей Михайлович Щербаков', 'Заведующий кафедрой информационных систем и прикладной информатики', 'teachers'),
    ('radchenko', 'Юрий Владимирович Радченко', 'Заведующий кафедрой информационной безопасности', 'teachers'),
    ('efimova', 'Елена Владимировна Ефимова', 'Заведующая кафедрой информационных технологий и программирования', 'teachers'),
)


def featured_news(post):
    published_at = timezone.localtime(post.published_at)
    return {
        'id': post.pk,
        'url': reverse('news_detail', args=(post.pk,)),
        'title': post.title,
        'summary': post.display_summary,
        'category': post.category.name if post.category else '',
        'photo': post.photo.url if post.photo else '',
        'photoAlt': post.photo_alt,
        'date': date_format(published_at, 'j E Y'),
        'dateTime': published_at.date().isoformat(),
    }


def event_details(event, *, past=False, compact=True):
    has_range = event.start != event.end
    show_year = past or not compact
    show_start_year = show_year and (not has_range or event.start.year != event.end.year)
    return {
        'id': event.pk,
        'url': event.get_absolute_url(),
        'title': event.preview_title if compact else event.title,
        'start': date_format(event.start, 'j E Y' if show_start_year else 'j E'),
        'startDateTime': event.start.isoformat(),
        'end': date_format(event.end, 'j E Y' if show_year else 'j E') if has_range else '',
        'endDateTime': event.end.isoformat(),
        'past': past,
        'openDay': event.is_open_day,
        'checklist': event.checklist,
    }


def home_data(post, upcoming_events, past_events):
    return {
        'images': {
            'newsFallback': static('faculty/images/faculty-practice.jpg'),
        },
        'portraits': [
            {'key': key, 'image': static(f'faculty/images/{key}.webp'), 'name': name, 'title': title, 'url': reverse(route)}
            for key, name, title, route in PORTRAITS
        ],
        'featured': featured_news(post) if post else None,
        'events': [
            *(event_details(event) for event in upcoming_events),
            *(event_details(event, past=True) for event in past_events),
        ],
    }
