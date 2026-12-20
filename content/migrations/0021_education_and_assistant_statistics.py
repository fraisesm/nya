import django.utils.timezone
from django.db import migrations, models


def create_editor_group(apps, schema_editor):
    database = schema_editor.connection.alias
    groups = apps.get_model('auth', 'Group').objects.using(database)
    types = apps.get_model('contenttypes', 'ContentType').objects.using(database)
    permissions = apps.get_model('auth', 'Permission').objects.using(database)
    group, _ = groups.get_or_create(name='Редакторы сайта')
    for model in ('Department', 'Document', 'EventPartner', 'FacultyEvent', 'NewsCategory', 'NewsPost', 'Program'):
        content_type, _ = types.get_or_create(app_label='content', model=model.lower())
        name = apps.get_model('content', model)._meta.verbose_name
        for action in ('add', 'change', 'view'):
            permission, _ = permissions.get_or_create(
                content_type=content_type, codename=f'{action}_{model.lower()}',
                defaults={'name': f'Can {action} {name}'},
            )
            group.permissions.add(permission)


class Migration(migrations.Migration):

    dependencies = [
        ('content', '0020_quiz_reset_menu_label'),
    ]

    operations = [
        migrations.AddField(
            model_name='eventpartner',
            name='auto_detect',
            field=models.BooleanField(default=True, help_text='При выключенной отметке соорганизатора можно выбрать вручную.', verbose_name='Подбирать по тексту события'),
        ),
        migrations.AddField(
            model_name='program',
            name='profiles',
            field=models.TextField(blank=True, help_text='По одному профилю на строку.', verbose_name='Профили'),
        ),
        migrations.CreateModel(
            name='AssistantQuestion',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('question', models.CharField(max_length=400, unique=True, verbose_name='Вопрос')),
                ('topic', models.CharField(max_length=40, verbose_name='Последняя тема ответа')),
                ('count', models.PositiveIntegerField(default=1, verbose_name='Число запросов')),
                ('last_asked', models.DateTimeField(default=django.utils.timezone.now, verbose_name='Последний запрос')),
            ],
            options={
                'verbose_name': 'Вопрос помощнику',
                'verbose_name_plural': 'Популярные вопросы помощнику',
                'ordering': ('-count', '-last_asked', 'pk'),
            },
        ),
        migrations.RunPython(create_editor_group, migrations.RunPython.noop),
    ]
