from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('content', '0009_admissionplan_facultyproject_sitesuggestion_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='facultyevent',
            name='description',
            field=models.TextField(blank=True, verbose_name='Описание'),
        ),
        migrations.AddField(
            model_name='facultyevent',
            name='kind',
            field=models.CharField(blank=True, choices=[(None, 'Определять по названию'), ('open_day', 'День открытых дверей'), ('conference', 'Конференция или лекция'), ('hackathon', 'Хакатон'), ('workshop', 'Мастер-класс или практикум'), ('olympiad', 'Олимпиада'), ('defense', 'Защита проекта'), ('cultural', 'Культурное событие'), ('other', 'Другое событие')], max_length=20, verbose_name='Тип события'),
        ),
        migrations.AddField(
            model_name='facultyevent',
            name='location',
            field=models.CharField(blank=True, max_length=240, verbose_name='Место проведения'),
        ),
    ]
