import { useLayoutEffect } from 'react';
import { createPortal } from 'react-dom';
import { createRoot } from 'react-dom/client';

import { Breadcrumbs, Footer, Header } from './chrome.jsx';
import { PasswordToggle, QuizQuestions } from './account.jsx';
import { EventArchive } from './events.jsx';
import FacultyHome from './home.jsx';
import { NewsArchive, NewsArticle } from './news.jsx';
import './sections.css';

function json(id) {
  const element = document.getElementById(id);
  return element && JSON.parse(element.textContent);
}

function SectionIntro({ section, urls }) {
  const parent = section.parent_slug && { url: urls[section.parent_slug], label: section.parent_label };
  return (
    <header className="fh-section-intro">
      <Breadcrumbs home={urls.home} parent={parent} title={section.title} />
      <h1 id="section-title">{section.title}</h1>
    </header>
  );
}

function Site({ chrome }) {
  const home = json('faculty-home-data');
  const section = json('faculty-section-data');
  const archive = json('faculty-news-data');
  const article = json('faculty-article-data');
  const events = json('faculty-event-data');

  useLayoutEffect(() => {
    const fallbackAnchors = document.querySelectorAll(
      '.faculty-home-fallback #news, .site-footer#contacts, .fh-intro-fallback #section-title, ' +
      '.fh-events-fallback :is(#events-list-title, #past-events)',
    );
    fallbackAnchors.forEach(element => element.removeAttribute('id'));
    document.body.classList.add('fh-ready');
    if (home) document.body.classList.add('fh-home-ready');
    if (archive || article) document.body.classList.add('fh-news-ready');
    if (events) document.body.classList.add('fh-events-ready');
    const anchor = window.location.hash.slice(1);
    if (anchor) requestAnimationFrame(() => document.getElementById(anchor)?.scrollIntoView());
  }, [home, archive, article, events]);

  return (
    <>
      {createPortal(<Header {...chrome} />, document.getElementById('react-header'))}
      {createPortal(<Footer {...chrome} />, document.getElementById('react-footer'))}
      {home && createPortal(<FacultyHome data={{ ...chrome, ...home }} />, document.getElementById('react-home'))}
      {section && createPortal(<SectionIntro section={section} urls={chrome.urls} />, document.getElementById('react-section-intro'))}
      {archive && createPortal(<NewsArchive data={archive} logo={chrome.images.logo} />, document.getElementById('react-news'))}
      {article && createPortal(<NewsArticle data={article} urls={chrome.urls} />, document.getElementById('react-article'))}
      {events && createPortal(<EventArchive data={events} />, document.getElementById('react-events'))}
    </>
  );
}

const chrome = json('faculty-site-data');
if (chrome?.urls) {
  createRoot(document.getElementById('react-site')).render(<Site chrome={chrome} />);
}

for (const mount of document.querySelectorAll('[data-password-toggle]')) {
  const field = mount.parentElement.querySelector('input[type="password"]');
  if (field) createRoot(mount).render(<PasswordToggle field={field} />);
}

const quizMount = document.getElementById('react-quiz');
if (quizMount) {
  const questions = json('faculty-quiz-data');
  const fallback = document.getElementById('quiz-fallback');
  createRoot(quizMount).render(<QuizQuestions questions={questions} fallback={fallback} />);
}
