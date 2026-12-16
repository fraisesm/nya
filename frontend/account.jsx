import { useLayoutEffect, useRef, useState } from 'react';

export function PasswordToggle({ field }) {
  const [visible, setVisible] = useState(false);
  useLayoutEffect(() => {
    field.type = visible ? 'text' : 'password';
  }, [field, visible]);
  const action = visible ? 'Скрыть' : 'Показать';
  const label = `${action} ${field.name.endsWith('2') ? 'повтор пароля' : 'пароль'}`;

  return (
    <button className="auth-password-toggle" type="button" aria-label={label} title={label}
      aria-controls={field.id} onClick={() => setVisible(!visible)}>
      <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor"
        strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {visible ? (
          <path d="M3 3l18 18M10.6 10.6a2 2 0 002.8 2.8M6.5 6.5C4 8.1 2.5 10.5 2 12c1.4 3.6 5.2 7 10 7a10 10 0 004.4-1M10 5.2a10.5 10.5 0 012-.2c4.8 0 8.6 3.4 10 7a11 11 0 01-2.7 3.9" />
        ) : (
          <><path d="M2 12c1.4-3.6 5.2-7 10-7s8.6 3.4 10 7c-1.4 3.6-5.2 7-10 7S3.4 15.6 2 12Z" /><circle cx="12" cy="12" r="3" /></>
        )}
      </svg>
    </button>
  );
}

export function QuizQuestions({ questions, fallback }) {
  const pageSize = 5;
  const pageCount = Math.ceil(questions.length / pageSize);
  const [answered, setAnswered] = useState(() => new Set(
    questions.filter(question => question.choices.some(choice => choice.checked)).map(question => question.id),
  ));
  const [page, setPage] = useState(0);
  const pageNumber = useRef(null);
  const focusPage = useRef(false);

  useLayoutEffect(() => {
    if (!focusPage.current) return;
    focusPage.current = false;
    pageNumber.current.focus({ preventScroll: true });
    pageNumber.current.scrollIntoView({ block: 'start', behavior: 'instant' });
  }, [page]);

  useLayoutEffect(() => {
    // Keep the server-rendered radios out of React's named radio groups.
    const fields = Array.from(fallback.querySelectorAll('input[name]'), input => [input, input.name]);
    fallback.hidden = true;
    fallback.disabled = true;
    fields.forEach(([input]) => input.removeAttribute('name'));
    return () => {
      fields.forEach(([input, name]) => { input.name = name; });
      fallback.hidden = false;
      fallback.disabled = false;
    };
  }, [fallback]);

  function changePage(nextPage, event) {
    if (nextPage > page) {
      const currentQuestions = questions.slice(page * pageSize, (page + 1) * pageSize);
      const missing = currentQuestions.find(question => !answered.has(question.id));
      if (missing) {
        event.currentTarget.form.elements.namedItem(`question_${missing.id}`)[0].reportValidity();
        return;
      }
    }
    focusPage.current = true;
    setPage(nextPage);
  }

  return (
    <div className="quiz-fields">
      {pageCount > 1 && <p className="quiz-page-number" ref={pageNumber} tabIndex={-1}>Страница {page + 1} из {pageCount}</p>}
      <label className="quiz-progress">
        Ответы {answered.size} из {questions.length}
        <progress value={answered.size} max={questions.length} />
      </label>
      {questions.map((question, index) => (
        <fieldset key={question.id} className="quiz-question" hidden={Math.floor(index / pageSize) !== page}>
          <legend>{index + 1}. {question.text}</legend>
          <div className="quiz-choices">
            {question.choices.map(choice => (
              <label key={choice.id}>
                <input type="radio" name={`question_${question.id}`} value={choice.id} required
                  defaultChecked={choice.checked} onChange={() => setAnswered(previous => new Set(previous).add(question.id))} />
                <span>{choice.text}</span>
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      <div className="quiz-pagination">
        {page > 0 && <button className="pill" type="button" onClick={event => changePage(page - 1, event)}>Назад</button>}
        {page < pageCount - 1
          ? <button className="pill pill--primary" type="button" onClick={event => changePage(page + 1, event)}>Далее</button>
          : <button className="pill pill--primary" type="submit">Узнать результат</button>}
      </div>
    </div>
  );
}
