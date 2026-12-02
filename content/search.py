from django.db.models import Func, Q, TextField


class CaseFold(Func):
    function = 'faculty_casefold'
    output_field = TextField()


def register_casefold(sender, connection, **kwargs):
    if connection.vendor == 'sqlite':
        # SQLite's built-in case-insensitive LIKE only folds ASCII by default.
        connection.connection.create_function(CaseFold.function, 1, str.casefold, deterministic=True)


def filter_text(queryset, query, *fields):
    query = query.casefold()
    if not query:
        return queryset

    aliases = {f'{field}_folded': CaseFold(field) for field in fields}
    matches = Q()
    for alias in aliases:
        matches |= Q(**{f'{alias}__contains': query})
    return queryset.alias(**aliases).filter(matches)
