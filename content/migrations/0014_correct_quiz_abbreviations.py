from importlib import import_module

from django.db import migrations


SEED = import_module('content.migrations.0012_seed_engagement')
ENGINEERING_QUESTIONS = [text for code, text, _ in SEED.QUESTIONS if code == 'pi']
APPLIED_QUESTIONS = [text for _, text, _ in SEED.QUESTIONS if text.startswith(('Студсовет принёс Excel', 'Выбери проект на выходные'))]

ENGINEERING = ('pi', 'ПИ · Программная инженерия', 'pri', 'ПРИ · Программная инженерия')
APPLIED = ('applied', 'Прикладная информатика', 'pi', 'ПИ · Прикладная информатика')


def update(apps, schema_editor, pairs, reverse=False):
    db = schema_editor.connection.alias
    directions = apps.get_model('content', 'QuizDirection').objects.using(db)
    questions = apps.get_model('content', 'QuizQuestion').objects.using(db)
    attempts = apps.get_model('content', 'QuizAttempt').objects.using(db)
    codes = {}
    titles = {}
    for old_code, old_title, code, title in pairs:
        directions.filter(code=old_code, title=old_title).update(title=title)
        directions.filter(code=old_code).update(code=code)
        codes[old_code] = code
        titles[old_title] = title

    if reverse:
        questions.filter(text__in=APPLIED_QUESTIONS, required_for__code='applied').update(required_for=None)
        questions.filter(text__in=ENGINEERING_QUESTIONS, required_for=None).update(required_for=directions.get(code='pi'))
    else:
        questions.filter(text__in=ENGINEERING_QUESTIONS, required_for__code='pri').update(required_for=None)
        questions.filter(text__in=APPLIED_QUESTIONS, required_for=None).update(required_for=directions.get(code='pi'))

    for attempt in attempts.iterator():
        updates = {}
        for question in attempt.questions:
            for choice in question['choices']:
                code = codes.get(choice.get('code'))
                if code:
                    choice.update(code=code, title=titles.get(choice['title'], choice['title']))
                    updates['questions'] = attempt.questions
        if title := titles.get(attempt.result.get('title')):
            updates['result'] = {**attempt.result, 'title': title}
        if updates:
            attempts.filter(pk=attempt.pk).update(**updates)


def forwards(apps, schema_editor):
    update(apps, schema_editor, (ENGINEERING, APPLIED))


def backwards(apps, schema_editor):
    update(apps, schema_editor, (APPLIED[2:] + APPLIED[:2], ENGINEERING[2:] + ENGINEERING[:2]), reverse=True)


class Migration(migrations.Migration):
    dependencies = [('content', '0013_quiz_direction_descriptions')]
    operations = [migrations.RunPython(forwards, backwards)]
