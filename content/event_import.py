from datetime import date

from django.db import transaction
from django.utils import timezone

from .models import FacultyEvent


IMPORTED_FIELDS = ('title', 'start', 'end', 'time', 'is_open_day', 'is_scientific', 'description')


@transaction.atomic
def update_imported_event(source_url, **fields):
    snapshot = {key: value.isoformat() if isinstance(value, date) else value for key, value in fields.items()}
    now = timezone.now()
    event, created = FacultyEvent.objects.select_for_update().get_or_create(
        source_url=source_url, defaults={**fields, 'imported_at': now, 'import_snapshot': snapshot},
    )
    if created:
        return event
    updated_fields = ['import_snapshot', 'imported_at']
    event.import_snapshot = {**event.import_snapshot, **snapshot}
    event.imported_at = now
    if not event.protect_edits:
        for key, value in fields.items():
            if getattr(event, key) != value:
                setattr(event, key, value)
                updated_fields.append(key)
    if len(updated_fields) > 2:
        updated_fields.append('updated_at')
    event.save(update_fields=updated_fields)
    return event
