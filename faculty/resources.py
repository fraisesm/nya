"""Published university resources used across the faculty site."""

OFFICIAL_LINKS = {
    'university_about': 'https://rsue.ru/universitet/',
    'university_details': 'https://rsue.ru/sveden/common/',
    'university_catering': 'https://rsue.ru/sveden/catering/',
    'library_history': 'https://library.rsue.ru/o-biblioteke/istoriya-biblioteki/',
    'faculty': 'https://rsue.ru/fakultety/FKTIB/',
    'faculty_history': (
        'https://rsue.ru/fakultety/FKTIB/doc/'
        'Стратегия%20развития%20факультета%202019-2024%20%28Карасев%20Д.Н.%29.pdf#page=4'
    ),
    'faculty_admissions': 'https://abit.rsue.ru/information/faculty/3/',
    'faculty_booklet': 'https://rsue.ru/abitur/pdf/abit_buklet.pdf#page=16',
    'faculty_community': 'https://vk.com/ktiib',
    'faculty_practice': 'https://rsue.ru/universitet/novosti/novosti.php?ELEMENT_ID=111951',
    'teachers': 'https://rsue.ru/sveden/employees/',
    'faculty_science': 'https://rsue.ru/fakultety/FKTIB/nauchnaya-rabota/',
    'science_events': 'https://rsue.ru/nauka/nauchnye-meropriyatiya/',
    'calendar': 'https://rsue.ru/rasp/',
    'achievement': 'https://rsue.ru/universitet/novosti/novosti.php?ELEMENT_ID=111774',
    'admissions': 'https://rsue.ru/abitur/',
    'applicant_guide': 'https://abit.rsue.ru/',
    'schedule': 'https://rasp.rsue.ru/',
    'student_documents': 'https://rsue.ru/studentam/dokumenty/',
    'student_notices': 'https://rsue.ru/studentam/obyavleniya/',
    'student_center': 'https://rsue.ru/universitet/mfc/',
    'student_portal': 'https://open.rsue.ru/',
    'library': 'https://library.rsue.ru/',
    'campus_map_embed': (
        'https://www.openstreetmap.org/export/embed.html?'
        'bbox=39.71425%2C47.2211%2C39.72175%2C47.22485&layer=mapnik&marker=47.222972%2C39.717977'
    ),
    'campus_map': (
        'https://yandex.com/maps/39/rostov-na-donu/house/'
        'bolshaya_sadovaya_ulitsa_69/Z0AYcQZnQEIAQFptfX5zc3VkZg%3D%3D/inside/'
    ),
}

ADMISSIONS_OFFICE = {'phone': '+7 (863) 237-02-60', 'phone_link': '+78632370260'}

DEAN_OFFICE = {
    'name': 'Евгений Николаевич Тищенко',
    'address': 'Ростов-на-Дону, ул. Большая Садовая, 69',
    'room': '305а',
    'phone': '+7 (863) 261-38-64',
    'phone_link': '+78632613864',
    'email': 'dekanat_kt_ib@mail.ru',
}

FACULTY_TEACHERS = (
    ('Информационные системы и прикладная информатика', 'Сергей Михайлович Щербаков',
     'Заведующий кафедрой, доктор экономических наук, профессор.',
     'https://rsue.ru/fakultety/FKTIB/kaf-ISIPI/'),
    ('Прикладная математика и технологии искусственного интеллекта', 'Юлия Гарьевна Чернышова',
     'Заведующая кафедрой, доктор экономических наук.',
     'https://rsue.ru/fakultety/FKTIB/kaf-FIPM/'),
    ('Информационные технологии и программирование', 'Елена Владимировна Ефимова',
     'Заведующая кафедрой, кандидат экономических наук, доцент.',
     'https://rsue.ru/fakultety/FKTIB/kaf-ITIZI/'),
    ('Информационная безопасность', 'Юрий Владимирович Радченко',
     'Заведующий кафедрой, кандидат экономических наук, доцент.',
     'https://rsue.ru/fakultety/FKTIB/informatsionnoy-bezopasnosti/'),
    ('Физическое воспитание, спорт и туризм', 'Элеонора Владимировна Мануйленко',
     'Заведующая кафедрой, кандидат педагогических наук, доцент.',
     'https://rsue.ru/fakultety/FKTIB/kaf-FVSIT/'),
)

PROGRAM_TEACHERS = (
    ('01.03.02 · Математическое и программное обеспечение систем искусственного интеллекта',
     'Алексей Олегович Серов ведёт методы компьютерной визуализации информации.',
     'https://rsue.ru/sveden/employees/pps/matematicheskoe-i-programmnoe-obespechenie-sistem-iskusstvennogo-intellekta_op0191.html'),
    ('09.04.04 · Системное и прикладное программное обеспечение',
     'Елена Владимировна Ефимова руководит производственной научно-исследовательской практикой.',
     'https://rsue.ru/sveden/employees/pps/sistemnoe-i-prikladnoe-programmnoe-obespechenie_op0073.html'),
    ('10.03.01 · Организация и технология защиты информации',
     'Юрий Владимирович Радченко ведёт сети и системы передачи информации.',
     'https://rsue.ru/sveden/employees/pps/organizaciya-i-tehnologiya-zaschity-informacii-po-otrasli-ili-v-sfere-professionalynoy-deyate_op0024.html'),
)

DEAN_DEPARTMENTS = (
    {
        'anchor': 'full-time-office',
        'title': 'Очный деканат',
        'name': 'Надежда Юрьевна Мисиченко',
        'room': '305',
        'phone': '+7 (863) 240-24-92',
        'phone_link': '+78632402492',
        'email': DEAN_OFFICE['email'],
        'hours': 'Пн–пт 08:30–16:00, сб 08:30–13:30, вс выходной.',
        'source': 'https://rsue.ru/fakultety/FKTIB/ochnoe-otdelenie/',
    },
    {
        'anchor': 'part-time-office',
        'title': 'Заочный деканат',
        'name': 'Ариадна Рауфовна Савская',
        'room': '309',
        'phone': '+7 (863) 261-38-79',
        'phone_link': '+78632613879',
        'email': 'dekanat.zaoch@yandex.ru',
        'hours': 'Пн–пт 09:00–17:00, сб 09:00–14:00, вс выходной.',
        'source': 'https://rsue.ru/fakultety/FKTIB/zaochnoe-otdelenie/',
    },
)
