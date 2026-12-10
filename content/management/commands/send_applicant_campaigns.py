from time import sleep
from urllib.parse import urlsplit

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from django.utils import timezone

from content.mailing import deliver_campaigns
from content.models import CampaignDelivery


class Command(BaseCommand):
    help = 'Отправляет поставленные в очередь письма абитуриентам с подтверждённой подпиской.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=100)
        parser.add_argument('--watch', action='store_true', help='Проверять очередь каждые 30 секунд.')
        parser.add_argument('--retry-campaign', type=int, help='Вернуть ошибочные письма одной рассылки в очередь.')

    def handle(self, *args, **options):
        limit = options['limit']
        if limit < 1:
            raise CommandError('Лимит должен быть положительным.')
        base_url = settings.FACULTY_PUBLIC_URL
        url = urlsplit(base_url)
        if url.scheme not in ('http', 'https') or not url.netloc:
            raise CommandError('FACULTY_PUBLIC_URL должен содержать полный адрес сайта.')
        status = CampaignDelivery.Status
        if options['retry_campaign']:
            count = CampaignDelivery.objects.filter(campaign_id=options['retry_campaign'], status=status.FAILED).update(
                status=status.PENDING, updated_at=timezone.now(),
            )
            self.stdout.write(f'Вернулось в очередь: {count}.')
        try:
            while True:
                close_old_connections()
                counts = deliver_campaigns(base_url, limit)
                if sum(counts.values()) or not options['watch']:
                    self.stdout.write(f'Отправлено: {counts[status.SENT]}, ошибок: {counts[status.FAILED]}, пропущено: {counts[status.SKIPPED]}.')
                if not options['watch']:
                    break
                sleep(30)
        except KeyboardInterrupt:
            return
