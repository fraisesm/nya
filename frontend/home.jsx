import { useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { createRoot } from 'react-dom/client';

import './home.css';

const milestones = [
  ['1962', 'Первая кафедра', 'Кафедра создавалась для применения вычислительной техники в управлении предприятиями.'],
  ['2013', 'Четыре кафедры', 'В одной структуре объединились математика, информационные системы, прикладная информатика и защита информации.'],
  ['2018', 'Новое направление подготовки', 'Факультет открыл направление «Фундаментальная информатика и информационные технологии».'],
  ['2023', 'RinHack', 'На VII региональном хакатоне работали свыше 270 участников из шести регионов.'],
];

function ExternalArrow() {
  return <span aria-hidden="true">↗</span>;
}

function ActionLink({ href, children, secondary = false }) {
  return (
    <a className={`fh-action${secondary ? ' fh-action--secondary' : ''}`} href={href}>
      {children}
    </a>
  );
}

function LinkList({ links }) {
  return <ul>{links.map(([label, url]) => <li key={label}><a href={url}>{label}</a></li>)}</ul>;
}

function Brand({ urls, images }) {
  return (
    <a className="fh-brand" href={urls.home} aria-label="КТиИБ РГЭУ (РИНХ), главная">
      <img src={images.logo} alt="" width="56" height="46" />
      <span><strong>КТиИБ</strong><small>РГЭУ (РИНХ)</small></span>
    </a>
  );
}

function Header({ urls, images, navigation }) {
  const [openPanel, setOpenPanel] = useState(null);
  const searchButton = useRef(null);
  const menuButton = useRef(null);
  const searchInput = useRef(null);

  useLayoutEffect(() => {
    if (openPanel === 'search') searchInput.current.focus();
  }, [openPanel]);

  function closePanelOnEscape(event) {
    if (event.key !== 'Escape' || !openPanel) return;
    (openPanel === 'search' ? searchButton : menuButton).current.focus();
    setOpenPanel(null);
  }

  return (
    <header className="fh-header" onKeyDown={closePanelOnEscape}>
      <div className="fh-container fh-header-bar">
        <Brand urls={urls} images={images} />
        <nav className="fh-desktop-nav" aria-label="Основная навигация">
          <LinkList links={navigation.map(({ label, url }) => [label, url])} />
        </nav>
        <div className="fh-header-actions">
          <button type="button" className="fh-circle-button" ref={searchButton} aria-label="Поиск по сайту"
            aria-controls="fh-search" aria-expanded={openPanel === 'search'}
            onClick={() => setOpenPanel(openPanel === 'search' ? null : 'search')}>
            <span className="fh-search-icon" aria-hidden="true" />
          </button>
          <a className="fh-account" href={urls.account}>Кабинет</a>
          <button type="button" className="fh-circle-button fh-menu-button" ref={menuButton} aria-label="Меню"
            aria-controls="fh-mobile-nav" aria-expanded={openPanel === 'menu'}
            onClick={() => setOpenPanel(openPanel === 'menu' ? null : 'menu')}>
            <span className="fh-menu-icon" aria-hidden="true" />
          </button>
        </div>
      </div>
      <form className="fh-container fh-search" id="fh-search" action={urls.search} method="get"
        role="search" hidden={openPanel !== 'search'}>
        <label className="visually-hidden" htmlFor="fh-search-input">Поиск по сайту</label>
        <input ref={searchInput} id="fh-search-input" name="q" type="search" placeholder="Поиск по сайту"
          maxLength="200" required />
        <button className="fh-account" type="submit">Найти</button>
      </form>
      <nav className="fh-container fh-mobile-nav" id="fh-mobile-nav" aria-label="Основная навигация"
        hidden={openPanel !== 'menu'}>
        <LinkList links={navigation.map(({ label, url }) => [label, url])} />
      </nav>
    </header>
  );
}

function Hero({ urls, images, contact }) {
  return (
    <section className="fh-container fh-hero" aria-labelledby="fh-title">
      <div className="fh-hero-content">
        <a className="fh-university" href={urls.university}>Факультет РГЭУ (РИНХ)<ExternalArrow /></a>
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

function Events({ events, urls }) {
  return (
    <section className="fh-container fh-events" id="events" aria-labelledby="fh-events-title">
      <div className="fh-section-header">
        <h2 id="fh-events-title">События факультета</h2>
        <a className="fh-text-link" href={urls.events}>Все события</a>
      </div>
      {events.length ? (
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
      ) : <p className="fh-lead">Пока нет опубликованных событий.</p>}
    </section>
  );
}

function Footer({ urls, images, contact, year }) {
  const groups = [
    ['Факультет', [['История', urls.history], ['Кафедры', urls.departments], ['Преподаватели', urls.teachers], ['Достижения', urls.achievements], ['Наука', urls.science]]],
    ['Учёба', [['Направления подготовки', urls.directions], ['Абитуриентам', urls.admissions], ['Студентам', urls.students], ['Документы', urls['student-documents']]]],
    ['Деканат', [[contact.phone, contact.phoneLink], [contact.email, `mailto:${contact.email}`], ['Обратная связь', `${urls.contacts}#feedback`]]],
  ];

  return (
    <footer className="fh-footer" id="contacts">
      <div className="fh-container">
        <div className="fh-footer-grid">
          <div className="fh-footer-brand">
            <Brand urls={urls} images={images} />
            <address>{contact.address}</address>
            <a className="fh-footer-social" href={urls.community}>Факультет ВКонтакте<ExternalArrow /></a>
          </div>
          {groups.map(([title, links]) => (
            <div className="fh-footer-group" key={title}><h2>{title}</h2><LinkList links={links} /></div>
          ))}
        </div>
        <div className="fh-footer-bottom">
          <span>© {year} КТиИБ РГЭУ (РИНХ)</span>
          <a href={urls.university}>Сайт университета<ExternalArrow /></a>
        </div>
      </div>
    </footer>
  );
}

function FacultyHome({ data }) {
  useLayoutEffect(() => {
    const fallbackAnchors = document.querySelectorAll('.faculty-home-fallback #news, .site-footer#contacts');
    const fallbackIds = Array.from(fallbackAnchors, anchor => anchor.id);
    fallbackAnchors.forEach(anchor => anchor.removeAttribute('id'));
    document.body.classList.add('fh-ready');
    const alignAnchor = requestAnimationFrame(() => {
      if (['#news', '#contacts', '#history', '#events', '#services'].includes(window.location.hash)) {
        document.getElementById(window.location.hash.slice(1)).scrollIntoView();
      }
    });
    return () => {
      cancelAnimationFrame(alignAnchor);
      document.body.classList.remove('fh-ready');
      fallbackAnchors.forEach((anchor, index) => { anchor.id = fallbackIds[index]; });
    };
  }, []);

  return (
    <div className="fh-page">
      {createPortal(<Header {...data} />, document.getElementById('react-header'))}
      <Hero {...data} />
      <Services urls={data.urls} />
      <History urls={data.urls} />
      <FacultyNews {...data} />
      <Events {...data} />
      {createPortal(<Footer {...data} />, document.getElementById('react-footer'))}
    </div>
  );
}

const data = JSON.parse(document.getElementById('faculty-home-data').textContent);
createRoot(document.getElementById('react-home')).render(<FacultyHome data={data} />);
