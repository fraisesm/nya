from django.urls import reverse

from .home import featured_news


def archive_data(context):
    route = reverse('news')
    query = context['filter_query']

    def filter_url(**values):
        parameters = query.copy()
        for key, value in values.items():
            if value:
                parameters[key] = value
            else:
                parameters.pop(key, None)
        encoded = parameters.urlencode()
        return f'{route}?{encoded}' if encoded else route

    fields = {}
    for field in context['filter_form']:
        choices = getattr(field.field, 'choices', ())
        if field.name == 'category':
            choices = [(str(value), label) for value, label in choices]
            field.field.choices = choices
        fields[field.name] = {
            'value': str(field.value() or ''),
            'options': [(str(value), str(label)) for value, label in choices],
            'errors': list(field.errors),
        }

    pagination = None
    if context['is_paginated']:
        page = context['page_obj']
        pagination = {
            'previous': filter_url(page=page.previous_page_number()) if page.has_previous() else '',
            'next': filter_url(page=page.next_page_number()) if page.has_next() else '',
            'current': page.number,
            'pages': [
                {'label': number, 'url': filter_url(page=number) if isinstance(number, int) else ''}
                for number in context['page_numbers']
            ],
        }

    return {
        'url': route,
        'posts': [featured_news(post) for post in context['news_posts']],
        'fields': fields,
        'categories': [
            {'label': label if value else 'Все новости', 'value': value, 'url': filter_url(category=value)}
            for value, label in fields['category']['options']
        ],
        'pagination': pagination,
        'hasFilters': context['has_filters'],
    }


def article_data(post, other_news):
    return {
        **featured_news(post),
        'categoryUrl': f"{reverse('news')}?category={post.category_id}" if post.category_id else '',
        'body': post.body,
        'source': post.public_source_url,
        'related': [featured_news(item) for item in other_news],
    }
