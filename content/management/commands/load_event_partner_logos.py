from pathlib import Path

from django.core.files.base import File
from django.core.management.base import BaseCommand
from django.db import transaction

from content.models import EventPartner


LOGO_DIR = Path(__file__).resolve().parents[2] / 'assets' / 'event_partners'
PARTNERS = {
    'axenix': ('Аксеникс', 'Axenix', True),
    'greece-burger': ('Greece Burger', 'GreeceBurger', True),
    'kept': ('Kept', 'Кэпт', True),
    'red-soft': ('РЕД СОФТ', 'RED SOFT\nРедСофт', True),
    'b1': ('Б1', 'Группа компаний Б1\nГК Б1', False),
    'fast-reports': ('Быстрые отчёты', 'Fast Reports\nFastReports', True),
    'data-lab': ('DataLab', 'Data Lab\nДата Лаб', True),
    'rinhack': ('RinHack', 'Ринхак', False),
    'accounting-faculty': ('Учётно-экономический факультет РГЭУ (РИНХ)', 'УЭФ', True),
    'ktiib': ('КТиИБ РГЭУ (РИНХ)', '', False),
    'rsue': ('РГЭУ (РИНХ)', '', False),
    'rnd-soft': ('РНД Софт', 'RNDSOFT\nРНДСофт', True),
    'mandrigal': ('Мандригал', '', True),
    'rubikon': ('Рубикон', '', True),
    'sva': ('Спецвузавтоматика', 'СВА', True),
    'technology-of-trust': ('Технологии Доверия', 'ТеДо', True),
    'finance-faculty': ('Факультет экономики и финансов РГЭУ (РИНХ)', 'ФЭиФ', True),
    'ai-center': ('Центр ИИ РГЭУ (РИНХ)', 'Центр ИИ', True),
    'center-invest': ('Банк «Центр-инвест»', 'Центр-инвест', True),
    'cic': ('Центр истинных ценностей', 'ЦИЦ', True),
}


class Command(BaseCommand):
    help = 'Добавляет логотипы соорганизаторов из комплекта проекта.'

    def handle(self, *args, **options):
        uploaded = 0
        for slug, (name, keywords, auto_detect) in PARTNERS.items():
            with transaction.atomic():
                partner, _ = EventPartner.objects.select_for_update().get_or_create(
                    name=name, defaults={'keywords': keywords, 'auto_detect': auto_detect},
                )
                if partner.logo and partner.logo.storage.exists(partner.logo.name):
                    continue
                filename = f'{slug}.webp'
                with (LOGO_DIR / filename).open('rb') as logo:
                    partner.logo.save(filename, File(logo), save=True)
                uploaded += 1
        self.stdout.write(f'Загружено логотипов: {uploaded}.')
