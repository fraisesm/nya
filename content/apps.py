from django.apps import AppConfig
from django.db.backends.signals import connection_created

from .search import register_casefold


class ContentConfig(AppConfig):
    name = 'content'
    verbose_name = 'Содержимое сайта'

    def ready(self):
        from . import updates  # noqa: F401

        connection_created.connect(register_casefold, dispatch_uid='content.register_casefold')
