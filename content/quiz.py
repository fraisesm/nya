from collections import defaultdict
from random import SystemRandom

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from .models import QuizAttempt, QuizChoice, QuizDirection, QuizQuestion, QuizSettings


RESULT_CODES = ('pi', 'ist')
rng = SystemRandom()


def random_questions(optional_count):
    available = QuizChoice.objects.filter(direction__is_active=True).select_related('direction').order_by('pk')
    questions = QuizQuestion.objects.filter(is_active=True).select_related('required_for').prefetch_related(
        Prefetch('choices', queryset=available, to_attr='active_choices'),
    )
    groups = defaultdict(list)
    optional = []
    for question in questions:
        if len(question.active_choices) < 2:
            continue
        if question.required_for:
            if any(choice.direction_id == question.required_for_id for choice in question.active_choices):
                groups[question.required_for.code].append(question)
        else:
            optional.append(question)
    if not set(RESULT_CODES).issubset(groups):
        return []
    selected = [rng.choice(group) for group in groups.values()]
    selected.extend(rng.sample(optional, min(optional_count, len(optional))))
    rng.shuffle(selected)
    snapshot = []
    for question in selected:
        choices = question.active_choices[:]
        rng.shuffle(choices)
        snapshot.append({'id': question.pk, 'text': question.text, 'choices': [
            {'id': choice.pk, 'text': choice.text, 'points': choice.points,
             'code': choice.direction.code, 'title': choice.direction.title, 'description': choice.direction.description}
            for choice in choices
        ]})
    return snapshot


def random_result(questions):
    results = {
        choice['code']: {'title': choice['title'], 'description': choice['description']}
        for question in questions for choice in question['choices'] if choice['code'] in RESULT_CODES
    }
    missing = set(RESULT_CODES) - results.keys()
    for direction in QuizDirection.objects.filter(code__in=missing):
        results[direction.code] = {'title': direction.title, 'description': direction.description}
    if all(code in results for code in RESULT_CODES):
        return results[rng.choice(RESULT_CODES)]


@login_required
@require_GET
def quiz(request):
    attempts = request.user.quiz_attempts
    attempt = attempts.filter(completed_at__isnull=False).order_by('-completed_at', '-pk').first() or attempts.first()
    if attempt:
        return redirect('faculty-quiz-attempt', pk=attempt.pk)
    config = QuizSettings.objects.first()
    if config and config.is_enabled:
        questions = random_questions(config.optional_count)
        if questions:
            attempt, _ = attempts.get_or_create(started_automatically=True, defaults={'questions': questions})
            return redirect('faculty-quiz-attempt', pk=attempt.pk)
    return render(request, 'account/quiz.html', {
        'title': config.title if config else QuizSettings.DEFAULT_TITLE,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def quiz_attempt(request, pk):
    attempt = get_object_or_404(QuizAttempt, user=request.user, pk=pk)
    config = QuizSettings.objects.first()
    public_questions = []
    answers = []
    if not attempt.completed_at:
        for item in attempt.questions:
            submitted = request.POST.get(f"question_{item['id']}")
            choices = [{'id': choice['id'], 'text': choice['text'], 'checked': str(choice['id']) == submitted}
                       for choice in item['choices']]
            public_questions.append({'id': item['id'], 'text': item['text'], 'choices': choices})
            answers.extend(choice for choice in item['choices'] if str(choice['id']) == submitted)
    if request.method == 'POST':
        if attempt.completed_at:
            return redirect('faculty-quiz-attempt', pk=pk)
        if len(answers) == len(attempt.questions):
            result = random_result(attempt.questions)
            if result:
                QuizAttempt.objects.filter(pk=pk, completed_at__isnull=True).update(result=result, completed_at=timezone.now())
                return redirect('faculty-quiz-attempt', pk=pk)
            messages.error(request, 'Не удалось сохранить результат. Попробуй позже.')
        else:
            messages.error(request, 'Выбери один вариант в каждом вопросе.')
    return render(request, 'account/quiz_attempt.html', {
        'title': config.title if config else QuizSettings.DEFAULT_TITLE, 'attempt': attempt, 'questions': public_questions,
    })
