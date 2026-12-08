import { LinkList } from './chrome.jsx';

import './home.css';

const milestones = [
  ['1962', 'Первая кафедра', 'Кафедра создавалась для применения вычислительной техники в управлении предприятиями.'],
  ['2013', 'Четыре кафедры', 'В одной структуре объединились математика, информационные системы, прикладная информатика и защита информации.'],
  ['2018', 'Новое направление подготовки', 'Факультет открыл направление «Фундаментальная информатика и информационные технологии».'],
  ['2023', 'RinHack', 'На VII региональном хакатоне работали свыше 270 участников из шести регионов.'],
];


function ActionLink({ href, children, secondary = false }) {
  return (
    <a className={`fh-action${secondary ? ' fh-action--secondary' : ''}`} href={href}>
      {children}
    </a>
  );
}


function Hero({ urls, images, contact }) {
  return (
    <section className="fh-container fh-hero" aria-labelledby="fh-title">
      <div className="fh-hero-content">
        <h1 id="fh-title">Компьютерные технологии и информационная безопасность</h1>
        <p>Программная инженерия, информационные системы, прикладная математика и защита данных.</p>
        <div className="fh-hero-actions">
          <a className="fh-hero-link" href={urls.directions}>Направления подготовки</a>
          <a className="fh-hero-link fh-hero-link--secondary" href={urls.admissions}>Как поступить</a>
        </div>
      </div>
      <figure className="fh-hero-photo">
        <img src={images.dean} alt="" width="1086" height="1448" fetchPriority="high" />
        <figcaption>
          <a href={urls['dean-office']}>{contact.deanName}</a>
          <span>Декан факультета КТиИБ</span>
        </figcaption>
      </figure>
      <a className="fh-scroll-next" href="#services" aria-label="Перейти к разделам факультета" />
    </section>
  );
}

function Services({ urls }) {
  const groups = [
    ['Абитуриентам', urls.admissions, [
      ['Правила приёма', urls['admission-documents']],
      ['Приёмная комиссия', `${urls.contacts}#admissions-office`],
    ]],
    ['Студентам', urls.students, [
      ['Расписание занятий', urls.schedule],
      ['Справки и документы', `${urls.students}#student-center-title`],
    ]],
    ['О факультете', urls.about, [
      ['Кафедры', urls.departments],
      ['Деканат', urls['dean-office']],
    ]],
  ];

  return (
    <nav className="fh-container fh-services" id="services" aria-label="Сервисы факультета" tabIndex={-1}>
      {groups.map(([label, url, links]) => (
        <div className="fh-service" key={label}>
          <a href={url} className="fh-service-title">{label}</a>
          <LinkList links={links} />
        </div>
      ))}
    </nav>
  );
}

function History({ urls }) {
  return (
    <section className="fh-container fh-history" id="history" aria-labelledby="fh-history-title">
      <div className="fh-history-intro">
        <p className="fh-kicker">История факультета</p>
        <h2 id="fh-history-title">От первых ЭВМ <span>к цифровым проектам</span></h2>
        <p className="fh-lead">История КТиИБ началась с кафедры, которая занималась машинной обработкой экономических данных.</p>
        <ActionLink href={urls.history} secondary>Вся история факультета</ActionLink>
      </div>
      <ol className="fh-milestones">
        {milestones.map(([year, title, description]) => (
          <li key={year}>
            <time dateTime={year}>{year}</time>
            <div><h3>{title}</h3><p>{description}</p></div>
          </li>
        ))}
      </ol>
    </section>
  );
}

function FacultyNews({ urls, featured, images }) {
  return (
    <section className="fh-news" id="news" aria-labelledby="fh-news-title">
      <div className="fh-container">
        <div className="fh-section-header">
          <h2 id="fh-news-title">Новости <span>факультета</span></h2>
          <a className="fh-text-link" href={urls.news}>Все новости</a>
        </div>
        {featured && (
          <article className="fh-feature" aria-labelledby="fh-feature-title">
            <a className="fh-feature-photo" href={featured.url} aria-labelledby="fh-feature-title">
              <img src={featured.photo || images.newsFallback} alt={featured.photo ? featured.photoAlt : ''} loading="lazy" />
              {!featured.photo && <span>Фото факультета</span>}
            </a>
            <div className="fh-feature-content">
              <div className="fh-feature-meta">
                <span className="fh-feature-label">Последняя новость</span>
                {featured.category && <span>{featured.category}</span>}
              </div>
              <h3 id="fh-feature-title"><a href={featured.url}>{featured.title}</a></h3>
              {featured.summary && <p>{featured.summary}</p>}
              <time dateTime={featured.dateTime}>{featured.date}</time>
              <ActionLink href={featured.url}>Читать новость</ActionLink>
            </div>
          </article>
        )}
      </div>
    </section>
  );
}

function EventChecklist({ event }) {
  const { checklist } = event;
  const panelId = `fh-event-checklist-${event.id}`;

  return (
    <div className="event-checklist">
      <button className="event-checklist-toggle" type="button" popoverTarget={panelId}
        title="Что взять с собой" aria-label="Что взять с собой" aria-haspopup="dialog">
        <span className="event-checklist-icon" aria-hidden="true" />
      </button>
      <div className="event-checklist-panel" id={panelId} popover="auto" role="dialog" aria-labelledby={`${panelId}-title`}>
        <div className="event-checklist-header">
          <div>
            <h3 id={`${panelId}-title`}>Что взять с собой</h3>
            <p>{checklist.label}</p>
          </div>
          <button type="button" className="event-checklist-close" popoverTarget={panelId} popoverTargetAction="hide"
            aria-label="Закрыть чек-лист">×</button>
        </div>
        <fieldset className="event-checklist-options">
          <legend className="visually-hidden">Что взять с собой</legend>
          {checklist.items.map(item => (
            <label key={item}><input type="checkbox" /><span>{item}</span></label>
          ))}
        </fieldset>
      </div>
    </div>
  );
}

export function EventCards({ events }) {
  return (
    <ul className="fh-event-list">{events.map(event => (
      <li key={event.id} className={event.openDay && !event.past ? 'fh-event--open-day' : undefined}>
        <div className="fh-event-date">
          <span>
            <time dateTime={event.startDateTime}>{event.start}</time>
            {event.end && <> – <time dateTime={event.endDateTime}>{event.end}</time></>}
          </span>
          {(event.checklist || event.past) && (
            <div className="fh-event-tools">
              {event.checklist && <EventChecklist event={event} />}
              {event.past && <span className="fh-event-status">Прошло</span>}
            </div>
          )}
        </div>
        <a href={event.url}>{event.title}</a>
      </li>
    ))}</ul>
  );
}

function Events({ events, urls }) {
  return (
    <section className="fh-container fh-events" id="events" aria-labelledby="fh-events-title">
      <div className="fh-section-header">
        <h2 id="fh-events-title">События факультета</h2>
        <a className="fh-text-link" href={urls.events}>Все события</a>
      </div>
      {events.length ? <EventCards events={events} /> : <p className="fh-lead">Пока нет опубликованных событий.</p>}
    </section>
  );
}

export default function FacultyHome({ data }) {
  return (
    <div className="fh-page">
      <Hero {...data} />
      <Services urls={data.urls} />
      <History urls={data.urls} />
      <FacultyNews {...data} />
      <Events {...data} />
    </div>
  );
}
