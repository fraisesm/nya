from datetime import timedelta
from os import environ
from time import sleep

from django.core.management import BaseCommand, CommandError, call_command
from django.db import close_old_connections


INTERVAL = timedelta(days=3)
RETRY_INTERVAL = timedelta(hours=1)


class Command(BaseCommand):
    help = 'Обновляет события и новости факультета при запуске и затем раз в три дня.'

    def handle(self, *args, **options):
        jobs = [('import_faculty_news', {'source': 'rsue', 'rsue_pages': 6, 'days': 7})]
        if environ.get('VK_ACCESS_TOKEN', '').strip():
            jobs.append(('import_faculty_news', {'source': 'vk', 'days': 7}))
        jobs.append(('import_faculty_events', {}))
        try:
            while True:
                close_old_connections()
                delay = INTERVAL
                try:
                    for job, arguments in jobs:
                        try:
                            call_command(job, **arguments, stdout=self.stdout, stderr=self.stderr)
                        except CommandError as error:
                            self.stderr.write(str(error))
                            delay = RETRY_INTERVAL
                finally:
                    close_old_connections()
                self.stdout.flush()
                self.stderr.flush()
                sleep(delay.total_seconds())
        except KeyboardInterrupt:
            self.stdout.write('Обновление событий остановлено.')
