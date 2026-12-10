import { EventCards } from './home.jsx';

export function EventArchive({ data }) {
  return (
    <div className="fh-event-archive">
      <section aria-labelledby="events-list-title">
        <h2 id="events-list-title">Ближайшие события</h2>
        {data.upcoming.length ? <EventCards events={data.upcoming} /> : <p className="fh-lead">Пока нет анонсов с подтверждённой датой.</p>}
        <div className="fn-article-actions">
          <a className="fn-button" href={data.subscriptions}>Подписаться на события</a>
          <a className="fn-reset" href={data.watchedEvents}>Мои события</a>
          <a className="fn-reset" href={data.calendar}>Календарь РГЭУ <span aria-hidden="true">↗</span></a>
        </div>
      </section>
      {data.past.length > 0 && (
        <section id="past-events" aria-labelledby="past-events-title">
          <h2 id="past-events-title">Прошедшие события</h2>
          <EventCards events={data.past} />
          {(data.previous || data.next) && (
            <nav className="fn-pagination" aria-label="Страницы архива событий">
              {data.previous && <a rel="prev" href={data.previous}>Назад</a>}
              {data.next && <a rel="next" href={data.next}>Далее</a>}
            </nav>
          )}
        </section>
      )}
    </div>
  );
}
