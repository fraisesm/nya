import { useLayoutEffect, useRef, useState } from 'react';

function ExternalArrow() {
  return <span aria-hidden="true">↗</span>;
}

export function LinkList({ links }) {
  return <ul>{links.map(([label, url]) => <li key={label}><a href={url}>{label}</a></li>)}</ul>;
}

export function Breadcrumbs({ home, parent, title }) {
  return (
    <nav className="fh-breadcrumbs" aria-label="Хлебные крошки">
      <ol>
        <li><a href={home}>Главная</a></li>
        {parent && <li><a href={parent.url}>{parent.label}</a></li>}
        <li><span aria-current="page">{title}</span></li>
      </ol>
    </nav>
  );
}

function Brand({ urls, images, current }) {
  return (
    <a className="fh-brand" href={urls.home} aria-label="КТиИБ РГЭУ (РИНХ), главная" aria-current={current}>
      <img src={images.logo} alt="" width="56" height="46" />
      <span><strong>КТиИБ</strong><small>РГЭУ (РИНХ)</small></span>
    </a>
  );
}

function Navigation({ items, submenuName }) {
  return (
    <ul className="fh-nav-links">
      {items.map(item => (
        <li key={item.url} className="fh-nav-group">
          <a href={item.url} aria-current={item.current || undefined}>{item.label}</a>
          {submenuName && item.children.length > 0 && (
            <details className="fh-subnav" name={submenuName}>
              <summary aria-label={`Подразделы «${item.label}»`}><span aria-hidden="true" /></summary>
              <ul>
                {item.children.map(child => (
                  <li key={child.url}>
                    <a href={child.url} aria-current={child.current || undefined}
                      data-section-dialog={child.dialog ? '' : undefined}
                      aria-haspopup={child.dialog ? 'dialog' : undefined}>{child.label}</a>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </li>
      ))}
    </ul>
  );
}

export function Header({ urls, images, navigation, route, query }) {
  const [openPanel, setOpenPanel] = useState(null);
  const searchButton = useRef(null);
  const menuButton = useRef(null);
  const searchInput = useRef(null);

  useLayoutEffect(() => {
    if (openPanel === 'search') searchInput.current.focus();
  }, [openPanel]);

  function closePanelOnEscape(event) {
    if (event.key !== 'Escape') return;
    const submenu = event.target.closest('.fh-subnav[open]');
    if (submenu) {
      submenu.open = false;
      submenu.querySelector('summary').focus();
      return;
    }
    if (!openPanel) return;
    (openPanel === 'search' ? searchButton : menuButton).current.focus();
    setOpenPanel(null);
  }

  return (
    <header className="fh-header" onKeyDown={closePanelOnEscape}>
      <div className="fh-container fh-header-bar">
        <Brand urls={urls} images={images} current={route === 'home' ? 'page' : undefined} />
        <nav className="fh-desktop-nav" aria-label="Основная навигация">
          <Navigation items={navigation} submenuName={route === 'home' ? undefined : 'desktop-sections'} />
        </nav>
        <div className="fh-header-actions">
          <button type="button" className="fh-circle-button" ref={searchButton} aria-label="Поиск по сайту"
            aria-controls="fh-search" aria-expanded={openPanel === 'search'}
            onClick={() => setOpenPanel(openPanel === 'search' ? null : 'search')}>
            <span className="fh-search-icon" aria-hidden="true" />
          </button>
          <a className="fh-account" href={urls.account} aria-current={route === 'account' ? 'page' : undefined}>Кабинет</a>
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
          maxLength="200" defaultValue={query} required />
        <button className="fh-account" type="submit">Найти</button>
      </form>
      <nav className="fh-container fh-mobile-nav" id="fh-mobile-nav" aria-label="Основная навигация"
        hidden={openPanel !== 'menu'}>
        <Navigation items={navigation} submenuName="mobile-sections" />
      </nav>
    </header>
  );
}

export function Footer({ urls, images, contact, year }) {
  const groups = [
    ['Факультет', [['История', urls.history], ['Кафедры', urls.departments], ['Преподаватели', urls.teachers], ['Достижения', urls.achievements], ['Наука', urls.science], ['Новости', urls.news], ['События', urls.events]]],
    ['Учёба', [['Направления подготовки', urls.directions], ['Абитуриентам', urls.admissions], ['Студентам', urls.students], ['Документы', urls['student-documents']]]],
    ['Деканат', [[contact.phone, contact.phoneLink], [contact.email, `mailto:${contact.email}`], ['Контакты', urls.contacts], ['Обратная связь', `${urls.contacts}#feedback`]]],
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
