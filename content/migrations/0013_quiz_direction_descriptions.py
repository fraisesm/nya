from importlib import import_module

from django.db import migrations, models


PREVIOUS = import_module('content.migrations.0012_seed_engagement').DIRECTIONS
CURRENT = (
    ('pi', 'ПИ · Программная инженерия', 'Здесь проектируют, разрабатывают и тестируют программное обеспечение. Направление может подойти, если тебе нравится продумывать архитектуру приложения и доводить его до рабочего выпуска.'),
    ('ist', 'ИСТ · Информационные системы и технологии', 'Здесь проектируют и сопровождают информационные системы. Направление может подойти, если тебе интересно, как связать данные, сервисы и работу пользователей в одной системе.'),
    ('fi', 'ФИ · Фундаментальная информатика и информационные технологии', 'Здесь изучают алгоритмы, теоретические основы информатики и методы решения вычислительных задач. Направление может подойти, если тебе нравится разбираться, почему решение работает и как сделать его эффективнее.'),
    ('pmi', 'ПМИ · Прикладная математика и информатика', 'Здесь строят математические модели, анализируют данные и проверяют гипотезы с помощью вычислений. Направление может подойти, если тебе интересно применять математику к практическим задачам.'),
    ('ib', 'ИБ · Информационная безопасность', 'Здесь изучают методы и средства защиты данных и информационных систем, оценивают риски и проектируют меры защиты. Направление может подойти, если тебе интересно находить слабые места и разбираться, как их устранить.'),
    ('applied', 'Прикладная информатика', 'Здесь изучают, как анализировать процессы организаций, автоматизировать рабочие операции и внедрять информационные системы. Направление может подойти, если тебе нравится выяснять потребности пользователей и подбирать для них рабочее решение.'),
)


def update_defaults(apps, db, before, after, old_title, new_title):
    apps.get_model('content', 'QuizSettings').objects.using(db).filter(title=old_title).update(title=new_title)
    Direction = apps.get_model('content', 'QuizDirection')
    Attempt = apps.get_model('content', 'QuizAttempt')
    by_code = {}
    by_result = {}
    for (code, title, description), (_, new_name, new_description) in zip(before, after, strict=True):
        directions = Direction.objects.using(db).filter(code=code)
        directions.filter(title=title).update(title=new_name)
        directions.filter(description=description).update(description=new_description)
        by_code[code] = (title, description, new_name, new_description)
        by_result[(title, description)] = (new_name, new_description)

    for attempt in Attempt.objects.using(db).all().iterator():
        updates = {}
        for question in attempt.questions:
            for choice in question['choices']:
                change = by_code.get(choice.get('code'))
                if change:
                    title, description, new_name, new_description = change
                    if (choice.get('title'), choice.get('description')) == (title, description):
                        choice.update(title=new_name, description=new_description)
                        updates['questions'] = attempt.questions
        result = by_result.get((attempt.result.get('title'), attempt.result.get('description')))
        if result:
            updates['result'] = {**attempt.result, 'title': result[0], 'description': result[1]}
        if updates:
            Attempt.objects.using(db).filter(pk=attempt.pk).update(**updates)


def forwards(apps, schema_editor):
    update_defaults(apps, schema_editor.connection.alias, PREVIOUS, CURRENT, 'Кто ты из КТиИБ?', 'Профориентационный тест')


def backwards(apps, schema_editor):
    update_defaults(apps, schema_editor.connection.alias, CURRENT, PREVIOUS, 'Профориентационный тест', 'Кто ты из КТиИБ?')


class Migration(migrations.Migration):
    dependencies = [('content', '0012_seed_engagement')]
    operations = [
        migrations.AlterField('quizsettings', 'title', models.CharField('Название теста', max_length=150, default='Профориентационный тест')),
        migrations.RunPython(forwards, backwards),
    ]
