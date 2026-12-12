from datetime import date
from io import BytesIO

import qrcode
from PIL import Image

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.urls import reverse

from .event_checklists import EventKind
from .flyers import flyer_partners
from .models import EventPartner, FacultyEvent


@override_settings(FACULTY_PUBLIC_URL='https://faculty.example')
class EventFlyerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.editor = User.objects.create_user(username='flyer-editor', is_staff=True)
        cls.editor.groups.add(Group.objects.get(name='Администраторы мероприятий'))
        cls.reader = User.objects.create_user(username='flyer-reader', is_staff=True)
        cls.event = FacultyEvent.objects.create(
            title='День открытых дверей факультета', is_open_day=True, time='12:00',
            start=date(2027, 3, 14), end=date(2027, 3, 14), location='Большая Садовая, 69, аудитория 307',
        )

    def test_editor_downloads_png_and_a4_pdf_with_canonical_event_qr(self):
        self.client.force_login(self.editor)
        url = reverse('admin:content_facultyevent_flyer', args=[self.event.pk])
        source = 'https://faculty.example' + self.event.get_absolute_url()
        self.assertContains(self.client.get(url), source)
        png = self.client.get(url, {'format': 'png'})
        self.assertIn('attachment;', png['Content-Disposition'])
        self.assertEqual(png['Content-Type'], 'image/png')
        self.assertIn('no-store', png['Cache-Control'])
        with Image.open(BytesIO(b''.join(png.streaming_content))) as image:
            self.assertEqual(image.size, (1080, 1350))
            qr = qrcode.QRCode(border=4)
            qr.add_data(source)
            qr.make()
            qr.box_size = round(139 * 1080 / 800) // (qr.modules_count + 2 * qr.border)
            expected = qr.make_image().get_image().convert('RGB')
            x, y = round(65 * 1080 / 800), round((1000 - 224 + 92) * 1080 / 800) - expected.height // 2
            actual = image.crop((x, y, x + expected.width, y + expected.height))
            self.assertEqual(actual.tobytes(), expected.tobytes())
        pdf = self.client.get(url, {'format': 'pdf'})
        self.assertEqual(pdf['Content-Type'], 'application/pdf')
        self.assertTrue(b''.join(pdf.streaming_content).startswith(b'%PDF-'))

    def test_only_event_editors_can_preview_and_only_published_events_can_export(self):
        url = reverse('admin:content_facultyevent_flyer', args=[self.event.pk])
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.editor)
        for status in (FacultyEvent.Status.DRAFT, FacultyEvent.Status.CANCELLED):
            self.event.status = status
            self.event.save()
            self.assertNotContains(self.client.get(url), 'Скачать PNG')
            self.assertEqual(self.client.get(url, {'format': 'preview'}).status_code, 200)
            self.assertEqual(self.client.get(url, {'format': 'pdf'}).status_code, 400)

    def test_title_takes_priority_and_the_description_can_supply_a_missing_kind(self):
        samples = (
            ('Открытая лекция об алгоритмах', 'Участников конференции приглашают на встречу.', EventKind.LECTURE),
            ('Приглашение в аудиторию 307', 'В главном корпусе пройдёт научный семинар.', EventKind.SEMINAR),
            ('Встреча студентов', 'В программе могут быть разные активности.', EventKind.OTHER),
        )
        for title, description, kind in samples:
            with self.subTest(title=title):
                event = FacultyEvent(title=title, description=description, is_scientific=True)
                self.assertEqual(event.event_kind, kind)

    def test_editor_can_edit_partner_catalogue_and_render_a_selected_list(self):
        self.client.force_login(self.editor)
        route = reverse('admin:content_eventpartner_changelist')
        self.assertContains(self.client.get(route), 'Банк «Центр-инвест»')
        self.assertEqual(EventPartner.objects.count(), 10)
        self.assertEqual(self.client.get(reverse('admin:content_eventpartner_add')).status_code, 200)
        self.event.partners.set(EventPartner.objects.all())
        url = reverse('admin:content_facultyevent_flyer', args=[self.event.pk])
        self.assertEqual(self.client.get(url, {'format': 'preview'}).status_code, 200)

    def test_partner_keywords_combine_with_manual_selection_and_can_be_turned_off(self):
        event = self.event
        bank = EventPartner.objects.get(name='Банк «Центр-инвест»')
        cube = EventPartner.objects.get(name='Ростовский ИТ-куб')
        event.title = 'Встреча РИНХа и Центр инвеста'
        event.description = 'Кейс подготовили в ИТ‑кубе. Рядом буквы ЦИЦП, а не название партнёра.'
        event.partners.add(bank)
        self.assertEqual(flyer_partners(event), [bank, cube])
        event.detect_partners = False
        self.assertEqual(flyer_partners(event), [bank])
