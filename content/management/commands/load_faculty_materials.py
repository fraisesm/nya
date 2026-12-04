from urllib.parse import quote

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError

from content.models import DOCUMENT_MAX_SIZE_MB, Department, Document, Program

from .import_faculty_news import RSUE, fetch


DEPARTMENTS = (
    ('Информационных систем и прикладной информатики', 'Заведующий — С. М. Щербаков. Кафедра занимается проектированием информационных систем, разработкой бизнес-приложений и анализом данных.'),
    ('Прикладной математики и технологий искусственного интеллекта', 'Заведующая — Ю. Г. Чернышова. Студенты изучают математическое моделирование, машинное обучение и методы анализа данных.'),
    ('Информационных технологий и программирования', 'Заведующая — Е. В. Ефимова. Кафедра готовит специалистов по разработке, тестированию и сопровождению программного обеспечения.'),
    ('Информационной безопасности', 'Заведующий — Ю. В. Радченко. Кафедра занимается защитой информации в системах и сетях.'),
    ('Физического воспитания, спорта и туризма', 'Заведующая — Э. В. Мануйленко. Кафедра организует занятия физической культурой и спортом.'),
)

BACHELOR = Program.EducationLevel.BACHELOR
MASTER = Program.EducationLevel.MASTER
PROGRAMS = (
    ('01.03.02', 'Прикладная математика и информатика', BACHELOR, 1, 'Математическое моделирование, алгоритмы и программные средства анализа данных.'),
    ('02.03.02', 'Фундаментальная информатика и информационные технологии', BACHELOR, 1, 'Алгоритмы, теория вычислений и разработка программных систем.'),
    ('09.03.02', 'Информационные системы и технологии', BACHELOR, 0, 'Проектирование, разработка и сопровождение информационных систем.'),
    ('09.03.03', 'Прикладная информатика', BACHELOR, 0, 'Автоматизация процессов, прикладные информационные системы и работа с данными.'),
    ('09.03.04', 'Программная инженерия', BACHELOR, 2, 'Проектирование архитектуры, разработка и тестирование программного обеспечения.'),
    ('10.03.01', 'Информационная безопасность', BACHELOR, 3, 'Организация и технологии защиты информации.'),
    ('38.03.05', 'Бизнес-информатика', BACHELOR, 0, 'Анализ бизнес-процессов и проектирование цифровых решений для организаций.'),
    ('01.04.02', 'Прикладная математика и информатика', MASTER, 1, 'Математические методы и их применение в программных системах.'),
    ('09.04.03', 'Прикладная информатика', MASTER, 0, 'Прикладные информационные системы и цифровые технологии.'),
    ('09.04.04', 'Программная инженерия', MASTER, 2, 'Проектирование и развитие программных систем.'),
    ('10.04.01', 'Информационная безопасность', MASTER, 3, 'Методы защиты информации и управление информационной безопасностью.'),
)

STUDENTS = Document.Section.STUDENTS
ADMISSIONS = Document.Section.ADMISSIONS
DOCUMENTS = (
    (STUDENTS, 'Правила внутреннего распорядка обучающихся', 'student-rules.pdf',
     '/sveden/files/Pravila_vnutrennego_rasporyadka_obuchayuschixsya_2023(1).pdf'),
    (STUDENTS, 'Положение о переводе, отчислении и восстановлении', 'transfers.pdf',
     '/sveden/files/vil/Pologhenie_o_poryadke_i_osnovaniyax_perevoda,_otchisleniya_i_vosstanovleniya_obuchayuschixsya(1).pdf'),
    (STUDENTS, 'Изменения к положению о переводе и восстановлении (ноябрь 2025)', 'transfers-amendment-1.pdf',
     '/sveden/files/eik/Izmeneniya_k_pologheniyu_o_poryadke_i_osnovaniyax_perevoda.pdf'),
    (STUDENTS, 'Изменения № 2 к положению о переводе и восстановлении', 'transfers-amendment-2.pdf',
     '/sveden/files/ain/Izmenenie_2_k_Pologheniyu_o_poryadke_i_osnovaniyax_perevoda,_otchisleniya_i_vosstanovleniya_obuchayuschixsya_SPO_i_VO.pdf'),
    (STUDENTS, 'Изменения № 3 к положению о переводе и восстановлении', 'transfers-amendment-3.pdf',
     '/sveden/files/mem/Izmeneniya_3_k_Pologheniyu_o_poryadke_i_osnovaniyax_perevoda,_otchisleniya_i_vosstanovleniya_obuchayuschixsya,_osvaivayuschix_obrazovatelynye_programmy_SPO_i_VO.pdf'),
    (ADMISSIONS, 'Правила приёма в бакалавриат, специалитет и магистратуру (2026)', 'admission-2026.pdf',
     '/sveden/files/vid/prav_pr_2026_(1).pdf'),
    (ADMISSIONS, 'Правила приёма в аспирантуру (2026)', 'postgraduate-admission-2026.pdf',
     '/sveden/files/rin/Pravila_asp_2026(1).pdf'),
)


def load_catalog():
    departments = [
        Department.objects.get_or_create(
            name=name, defaults={'description': description, 'display_order': position, 'is_published': True},
        )[0]
        for position, (name, description) in enumerate(DEPARTMENTS)
    ]
    for position, (code, title, level, department, description) in enumerate(PROGRAMS):
        Program.objects.get_or_create(code=code, defaults={
            'title': title, 'education_level': level, 'department': departments[department],
            'description': description, 'display_order': position, 'is_published': True,
        })


class Command(BaseCommand):
    help = 'Наполняет каталог КТИиИБ и сохраняет локальные копии официальных документов.'

    def handle(self, *args, **options):
        load_catalog()
        self.stdout.write(f'Каталог: {len(DEPARTMENTS)} кафедр, {len(PROGRAMS)} направлений')
        failures = []
        added = 0
        for position, (section, title, filename, path) in enumerate(DOCUMENTS):
            if Document.objects.filter(section=section, title=title).exists():
                continue
            try:
                data = fetch(RSUE + quote(path, safe='/(),_'), limit=DOCUMENT_MAX_SIZE_MB * 1024 * 1024)
                if not data.startswith(b'%PDF-'):
                    raise ValueError('Университет вернул файл другого формата')
                document = Document(section=section, title=title, display_order=position, is_published=True)
                document.file.save(filename, ContentFile(data), save=True)
                added += 1
            except (OSError, ValueError) as error:
                failures.append(f'{title}: {error}')
        self.stdout.write(f'Загружено документов: {added}')
        if failures:
            raise CommandError('\n'.join(failures))
