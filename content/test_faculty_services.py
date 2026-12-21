from datetime import date, timedelta

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from .management.commands.import_faculty_events import parse_open_day, parse_report_date, parse_science_events
from .models import AssistantQuestion, Department, Document, FacultyEvent, Program


class FacultyAssistantTests(TestCase):
    def test_answers_use_local_links_and_route_complex_questions(self):
        examples = (
            ('Где взять справку об обучении?', '/students/#student-center-title'),
            ('Какие документы нужны для поступления?', '/admissions/#admission-documents'),
            ('Сколько баллов нужно для поступления на бюджет?', 'tel:+78632370260'),
            ('Могу ли я взять академический отпуск на заочном?', 'tel:+78632613879'),
            ('Когда день открытых дверей?', '/events/'),
        )
        for question, expected in examples:
            with self.subTest(question=question):
                reply = self.client.post(reverse('faculty-assistant'), {'question': question})
                self.assertEqual(reply.status_code, 200)
                self.assertIn(expected, [link['href'] for link in reply.json()['links']])

    def test_handles_spam_and_empty_questions(self):
        url = reverse('faculty-assistant')
        self.assertIn('не издевайся', self.ask('аааааааа')['answer'])
        self.assertEqual(self.client.post(url, {'question': '  '}).status_code, 400)

    def ask(self, question, **context):
        return self.client.post(reverse('faculty-assistant'), {'question': question, **context}).json()

    def test_statistics_aggregate_questions_without_contact_details(self):
        self.ask('Как узнать расписание?  student@example.com +7 (863) 111-22-33')
        self.ask('КАК УЗНАТЬ РАСПИСАНИЕ?')
        question = AssistantQuestion.objects.get()
        self.assertEqual(question.question, 'как узнать расписание')
        self.assertEqual(question.topic, 'schedule')
        self.assertEqual(question.count, 2)

    def test_comparison_easter_egg_works_beyond_a_single_university(self):
        cases = ('РИНХ или ДГТУ?', 'ЮФУ vs РГЭУ', 'МГУ или ВШЭ?', 'РИНХ / Неизвестный вуз',
                 'Сравни РИНХ и что угодно', 'Что лучше, Python или Java?', 'Сравни красное и синее')
        for question in cases:
            with self.subTest(question=question):
                result = self.ask(question)
                self.assertEqual(result['topic'], 'rinh-0')
                self.assertIn('РИНХ', result['answer'])
                self.assertIn('говно', result['answer'])
        self.assertEqual(self.ask('А ещё?', topic='rinh-0')['topic'], 'rinh-1')
        self.assertEqual(self.ask('Что такое РИНХ?')['topic'], 'university')
        self.assertIn('/admissions/#admission-documents', [link['href'] for link in
                      self.ask('Какие документы для поступления в РИНХ, онлайн или лично?')['links']])

    def test_jokes_about_stirlitz_rotate_when_asked_for_another(self):
        first = self.ask('Расскажи анекдтоты про Штирлица')
        second = self.ask('Ещё один', topic=first['topic'])
        self.assertIn('Штирлиц', first['answer'])
        self.assertIn('Штирлиц', second['answer'])
        self.assertNotEqual(first['answer'], second['answer'])

    def test_assistant_offers_a_joke_once_after_three_misses(self):
        context = {'topic': '', 'misses': 0}
        for miss in range(1, 5):
            result = self.ask('Жирафф', **context)
            self.assertFalse(result['recognized'])
            self.assertEqual(result['suggest_joke'], miss == 3)
            context = {key: result[key] for key in context}
        self.assertEqual(AssistantQuestion.objects.get(question='жирафф').unanswered_count, 4)
        accepted = self.ask('Да, давай', **context)
        self.assertTrue(accepted['topic'].startswith('joke-mixed-'))
        self.assertEqual(accepted['misses'], 0)
        declined = self.ask('Нет, спасибо', **context)
        self.assertFalse(declined['suggest_joke'])
        self.assertEqual(declined['misses'], 0)
        responded = self.ask('Где расписание? Жирафф?', topic='', misses=2)
        self.assertEqual(responded['misses'], 0)
        self.assertFalse(responded['suggest_joke'])

    def test_joke_collections_rotate_without_repeating(self):
        for prompt, total in (
            ('Расскажи шутку', 16),
            ('Расскажи анекдот про Штирлица', 9),
            ('Про Штирлица и осьминога', 2),
            ('Анекдот про русского, немца и француза', 5),
        ):
            with self.subTest(prompt=prompt):
                turn = self.ask(prompt)
                first = turn['answer']
                heard = {first}
                for _ in range(total - 1):
                    turn = self.ask('Ещё один', topic=turn['topic'])
                    heard.add(turn['answer'])
                self.assertEqual(len(heard), total)
                self.assertEqual(self.ask('Ещё один', topic=turn['topic'])['answer'], first)
                if total == 9:
                    self.assertEqual(sum('осьминог' in joke.casefold() for joke in heard), 2)

    def test_casual_chat_does_not_get_in_the_way_of_a_real_question(self):
        self.assertIn('мог промахнуться', self.ask('Ты тупой?')['answer'].lower())
        self.assertIn('Космическую делегацию', self.ask('У вас есть НЛО?')['answer'])
        result = self.ask('Где расписание и расскажи анекдот про Штирлица')
        self.assertIn('/students/#student-schedule', [link['href'] for link in result['links']])
        self.assertIn('Штирлиц', result['answer'])

    def test_short_follow_ups_keep_and_can_change_the_office(self):
        initial = self.ask('Где заочный деканат?')
        saturday = self.ask('А в субботу?', topic=initial['topic'])
        self.assertIn('сб 09:00–14:00', saturday['answer'])
        self.assertNotIn('кабинет', saturday['answer'])
        full_time = self.ask('А очный?', topic=saturday['topic'])
        self.assertIn('Очный деканат', full_time['answer'])
        cost = self.ask('А сколько стоит?', topic=self.ask('Как поступить?')['topic'])
        self.assertIn('tel:+78632370260', [link['href'] for link in cost['links']])

    def test_two_questions_can_return_two_distinct_answers(self):
        result = self.ask('Где взять справку об обучении и как узнать расписание?')
        self.assertIn('Моём МФЦ', result['answer'])
        self.assertIn('учебную группу', result['answer'])
        self.assertEqual(len(result['links']), 2)

    def test_assistant_introduces_itself_and_lists_faculty_sources(self):
        for question in ('Кто ты?', 'Ты GigaChat?', 'Какая ты модель?', 'А модель какая?'):
            with self.subTest(question=question):
                identity = self.ask(question)
                self.assertEqual('Я ГигаЧат, помощник факультета КТиИБ.', identity['answer'])
        sources = self.ask('А на чём?', topic=identity['topic'])
        self.assertIn('опубликованные документы', sources['answer'])
        self.assertIn('/events/', [link['href'] for link in sources['links']])
        combined = self.ask('Какая у тебя модель и на чём ты обучен?')
        self.assertIn('Я ГигаЧат, помощник факультета КТиИБ.', combined['answer'])
        self.assertIn('опубликованные документы', combined['answer'])

    def test_assistant_recognizes_typos_and_wrong_keyboard_layout(self):
        examples = (
            ('Где распсиание?', '/students/#student-schedule'),
            ('Где взять саправку?', '/students/#student-center-title'),
            ('Как получить спраку?', '/students/#student-center-title'),
            ('Какие докумнты нужны для паступления?', '/admissions/#admission-documents'),
            ('ulf hfcgbcfybt?', '/students/#student-schedule'),
        )
        for question, expected in examples:
            with self.subTest(question=question):
                result = self.ask(question)
                self.assertIn(expected, [link['href'] for link in result['links']])
        self.assertIn('помощник факультета', self.ask('Ты гигачта?')['answer'])
        self.assertIn('помощник факультета', self.ask('rnj ns?')['answer'])
        self.assertEqual(self.ask('жирафф')['links'], [])

    def test_typo_recovery_preserves_unambiguous_admission_and_contact_questions(self):
        cost = self.ask('Сколько стоит контракт?')
        self.assertIn('tel:+78632370260', [link['href'] for link in cost['links']])
        contacts = self.ask('Как узнать контакт?')
        self.assertIn('Чьи контакты нужны', contacts['answer'])
        dean = self.ask('Где заочныи деканат?')
        saturday = self.ask('А в суботу?', topic=dean['topic'])
        self.assertIn('сб 09:00–14:00', saturday['answer'])

    def test_ambiguous_documents_question_asks_for_context(self):
        result = self.ask('Документы')
        self.assertEqual(result['topic'], 'documents')
        result = self.ask('Для поступления', topic=result['topic'])
        self.assertIn('документ об образовании', result['answer'])

    def test_event_answer_uses_upcoming_published_calendar_dates(self):
        today = timezone.localdate()
        FacultyEvent.objects.create(
            title='Прошлый день открытых дверей', start=today - timedelta(days=1), end=today - timedelta(days=1),
            source_url='https://www.rsue.ru/past', is_open_day=True,
        )
        event = FacultyEvent.objects.create(
            title='День открытых дверей университета', start=today, end=today, time='13:30',
            source_url='https://www.rsue.ru/upcoming', is_open_day=True,
        )
        result = self.ask('Когда ДОД?')
        self.assertIn('13:30', result['answer'])
        self.assertIn(event.title, result['answer'])
        self.assertNotIn('Прошлый', result['answer'])
        self.assertIn(reverse('event_detail', args=(event.pk,)), [link['href'] for link in result['links']])
        self.assertEqual([source['href'] for source in result['sources']], [event.get_absolute_url(), event.source_url])
        follow_up = self.ask('А что взять?', topic=result['topic'])
        self.assertIn('Паспорт', follow_up['answer'])
        self.assertIn(event.get_absolute_url(), [source['href'] for source in follow_up['sources']])

    def test_sources_distinguish_official_pages_actions_and_published_documents(self):
        document = Document.objects.create(title='Правила приёма', file='documents/rules.pdf',
                                           section=Document.Section.ADMISSIONS, is_published=True)
        hidden = Document.objects.create(title='Черновик правил', file='documents/draft.pdf',
                                         section=Document.Section.ADMISSIONS, is_published=False)
        result = self.ask('Какие документы нужны для поступления?')
        self.assertIn(f'/admissions/documents/#document-{document.pk}', [link['href'] for link in result['sources']])
        self.assertNotIn(f'/admissions/documents/#document-{hidden.pk}', [link['href'] for link in result['sources']])
        result = self.ask('Какие баллы нужны на бюджет?')
        self.assertTrue(any(link['href'].startswith('tel:') for link in result['links']))
        self.assertFalse(any(link['href'].startswith('tel:') for link in result['sources']))
        self.assertIn('https://rsue.ru/abitur/', [link['href'] for link in result['sources']])

    def test_food_question_switches_from_certificate_context_and_unknown_question_shows_sourced_fact(self):
        first = self.ask('Где взять справку?')
        meal = self.ask('где покушать', topic=first['topic'])
        self.assertIn('столовых', meal['answer'])
        self.assertNotIn('МФЦ', meal['answer'])
        self.assertTrue(meal['sources'])
        fact = self.ask('где взять телепорт', topic=first['topic'])
        self.assertIn('1931', fact['answer'])
        self.assertIn('https://rsue.ru/universitet/', [link['href'] for link in fact['sources']])
        self.assertNotEqual(fact['answer'], self.ask('ещё', topic=fact['topic'])['answer'])
        self.assertIn('Ростовский государственный экономический университет', self.ask('Расскажи про институт')['answer'])

    def test_program_lookup_returns_a_local_card_by_code_and_inflected_name(self):
        department = Department.objects.create(name='Программирование', is_published=True)
        program = Program.objects.create(
            code='09.03.04', title='Программная инженерия', department=department,
            education_level=Program.EducationLevel.BACHELOR, is_published=True,
        )
        for question in ('Что за 09.03.04?', 'Расскажи о программной инженерии'):
            with self.subTest(question=question):
                result = self.ask(question)
                self.assertIn(program.title, result['answer'])
                self.assertIn(f'/directions/#program-{program.pk}', [link['href'] for link in result['links']])


class FacultyEventDateTests(SimpleTestCase):
    def test_open_day_uses_event_date_instead_of_publication_date(self):
        detail = (
            '<span class="news-date-time">16 ноября 2026</span>'
            '<h3>День открытых дверей</h3><div>Приглашаем абитуриентов<br>'
            '<b>Когда:</b> 21 ноября в 13.30</div></div>'
        )
        self.assertEqual(parse_open_day(detail, date(2026, 11, 16)), (date(2026, 11, 21), '13:30'))

    def test_science_invitation_preserves_date_range(self):
        html = (
            '<h1>РГЭУ приглашает Вас принять участие в:</h1><ul>'
            '<li>Научная конференция, 04–05 декабря 2026 года. <a href="/nauka/pismo.pdf">Письмо</a></li>'
            '<li>Форум, 31 ноября 2026 года. <a href="/nauka/forum.pdf">Письмо</a></li></ul>'
        )
        self.assertEqual(list(parse_science_events(html)), [(
            'Научная конференция', date(2026, 12, 4), date(2026, 12, 5), 'https://www.rsue.ru/nauka/pismo.pdf',
        )])

    def test_science_report_requires_explicit_event_date(self):
        title = 'День математика отметили в РГЭУ (РИНХ)'
        published = date(2026, 12, 2)
        self.assertEqual(parse_report_date(title, '1 декабря состоялось празднование.', published), date(2026, 12, 1))
        self.assertIsNone(parse_report_date(title, 'Мероприятие состоялось в РГЭУ.', published))
