import { Breadcrumbs } from './chrome.jsx';

import './news.css';

function PublicationDate({ post }) {
  return <time dateTime={post.dateTime}>{post.date}</time>;
}

function NewsCard({ post, logo }) {
  return (
    <article className="fn-card">
      <a href={post.url} aria-labelledby={`fn-title-${post.id}`}>
        {post.photo ? (
          <img className="fn-card-image" src={post.photo} alt={post.photoAlt} loading="lazy" decoding="async" />
        ) : (
          <div className="fn-card-image fn-card-placeholder" aria-hidden="true"><img src={logo} alt="" /></div>
        )}
        <div className="fn-card-copy">
          {post.category && <p className="fn-category">{post.category}</p>}
          <h2 id={`fn-title-${post.id}`}>{post.title}</h2>
          {post.summary && <p className="fn-card-summary">{post.summary}</p>}
        </div>
        <PublicationDate post={post} />
      </a>
    </article>
  );
}

function SelectControl({ name, label, field }) {
  return (
    <label className="fn-control">
      <span>{label}</span>
      <select name={name} defaultValue={field.value}>
        {field.options.map(([value, option]) => <option value={value} key={value}>{option}</option>)}
      </select>
    </label>
  );
}

function NewsFilters({ data }) {
  const { url, fields, categories } = data;
  const errors = Object.values(fields).flatMap(field => field.errors);
  const filtersOpen = Boolean(fields.q.value || fields.year.value || fields.sort.value || errors.length);
  return (
    <div className="fn-filters">
      {categories.length > 1 && (
        <nav className="fn-categories" aria-label="Категории новостей">
          {categories.map(category => (
            <a key={category.value} href={category.url}
              aria-current={category.value === fields.category.value ? 'true' : undefined}>{category.label}</a>
          ))}
        </nav>
      )}
      <details className="fn-filter-details" open={filtersOpen}>
        <summary>Поиск и фильтры</summary>
        {errors.length > 0 && (
          <div className="form-notice-error" role="alert">
            <p>Проверьте указанные параметры или сбросьте фильтры.</p>
            <ul>{errors.map((error, index) => <li key={index}>{error}</li>)}</ul>
          </div>
        )}
        <form className="fn-filter-form" action={url} method="get" role="search" aria-label="Поиск по новостям">
          <input type="hidden" name="category" value={fields.category.value} />
          <label className="fn-control">
            <span>Поиск по новостям</span>
            <input type="search" name="q" maxLength="200" placeholder="Заголовок или тема" defaultValue={fields.q.value} />
          </label>
          <SelectControl name="year" label="Год" field={fields.year} />
          <SelectControl name="sort" label="Сортировка" field={fields.sort} />
          <div className="fn-filter-actions">
            <button type="submit" className="fn-button">Найти</button>
            {(data.hasFilters || filtersOpen) && <a className="fn-reset" href={url}>Сбросить</a>}
          </div>
        </form>
      </details>
    </div>
  );
}

function Pagination({ pagination }) {
  return (
    <nav className="fn-pagination" aria-label="Страницы новостей">
      {pagination.previous && <a href={pagination.previous} rel="prev">Назад</a>}
      {pagination.pages.map(({ label, url }, index) => {
        if (!url) return <span key={index}>{label}</span>;
        return label === pagination.current
          ? <span key={index} aria-current="page" aria-label={`Страница ${label}`}>{label}</span>
          : <a key={index} href={url} aria-label={`Страница ${label}`}>{label}</a>;
      })}
      {pagination.next && <a href={pagination.next} rel="next">Далее</a>}
    </nav>
  );
}

export function NewsArchive({ data, logo }) {
  const hasErrors = Object.values(data.fields).some(field => field.errors.length);
  return (
    <div className="fn-archive">
      <NewsFilters data={data} />
      {data.posts.length > 0 ? (
        <ul className="fn-grid" aria-label="Публикации факультета">
          {data.posts.map(post => <li key={post.id}><NewsCard post={post} logo={logo} /></li>)}
        </ul>
      ) : !hasErrors && (
        <p className="fn-empty">{data.hasFilters ? 'По выбранным условиям новости не найдены.' : 'Новости пока не опубликованы'}</p>
      )}
      {data.pagination && <Pagination pagination={data.pagination} />}
    </div>
  );
}

export function NewsArticle({ data: post, urls }) {
  return (
    <article className="fn-article" aria-labelledby="fn-article-title">
      <header className="fh-section-intro fn-article-header">
        <Breadcrumbs home={urls.home} parent={{ url: urls.news, label: 'Новости' }} title={post.title} />
        <h1 id="fn-article-title">{post.title}</h1>
        <div className="fn-article-meta">
          {post.category && <a href={post.categoryUrl}>{post.category}</a>}
          <PublicationDate post={post} />
        </div>
      </header>
      <div className={post.related.length ? 'fn-article-layout fn-article-layout--aside' : 'fn-article-layout'}>
        <div className="fn-article-copy">
          {post.photo && <img className="fn-article-photo" src={post.photo} alt={post.photoAlt} fetchPriority="high" />}
          <div className="fn-prose">
            {post.body.split(/\r?\n\s*\r?\n/).map((paragraph, index) => <p key={index}>{paragraph}</p>)}
          </div>
          <div className="fn-article-actions">
            <a className="fn-button" href={urls.news}>К списку новостей</a>
            {post.source && <a className="fn-reset" href={post.source}>Первоисточник <span aria-hidden="true">↗</span></a>}
          </div>
        </div>
        {post.related.length > 0 && (
          <aside className="fn-related" aria-labelledby="fn-related-title">
            <h2 id="fn-related-title">Другие новости</h2>
            <ul>{post.related.map(item => (
              <li key={item.id}><a href={item.url}><PublicationDate post={item} />{item.title}</a></li>
            ))}</ul>
          </aside>
        )}
      </div>
    </article>
  );
}
