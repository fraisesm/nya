import { useEffect, useRef, useState } from 'react';

const ADVANCE_MS = 6500;
const TRANSITION_MS = 1020;
const MOTION_QUERY = '(prefers-reduced-motion: reduce)';

export function PortraitCarousel({ portraits }) {
  const [frame, setFrame] = useState({ current: 0, previous: null, direction: 1 });
  const [playing, setPlaying] = useState(() => !window.matchMedia(MOTION_QUERY).matches);
  const [hovered, setHovered] = useState(false);
  const [visible, setVisible] = useState(() => !document.hidden);
  const touchStart = useRef(null);
  const rotating = playing && !hovered && visible;
  const count = portraits.length;

  useEffect(() => {
    if (!rotating || count < 2) return;
    const timer = window.setTimeout(() => {
      const next = new Image();
      next.fetchPriority = 'low';
      next.src = portraits[(frame.current + 1) % count].image;
    }, 2500);
    return () => window.clearTimeout(timer);
  }, [rotating, count, frame.current, portraits]);

  useEffect(() => {
    const motion = window.matchMedia(MOTION_QUERY);
    const syncMotion = event => { if (event.matches) setPlaying(false); };
    const syncVisibility = () => setVisible(!document.hidden);
    motion.addEventListener('change', syncMotion);
    document.addEventListener('visibilitychange', syncVisibility);
    return () => {
      motion.removeEventListener('change', syncMotion);
      document.removeEventListener('visibilitychange', syncVisibility);
    };
  }, []);

  useEffect(() => {
    if (!rotating || count < 2) return;
    const timer = window.setTimeout(() => setFrame(({ current }) => ({
      current: (current + 1) % count, previous: current, direction: 1,
    })), ADVANCE_MS);
    return () => window.clearTimeout(timer);
  }, [rotating, count, frame.current]);

  useEffect(() => {
    if (frame.previous === null) return;
    const timer = window.setTimeout(() => setFrame(value => ({ ...value, previous: null })), TRANSITION_MS);
    return () => window.clearTimeout(timer);
  }, [frame.current, frame.previous]);

  function select(next, direction) {
    if (next === frame.current) return;
    setPlaying(false);
    setFrame({ current: next, previous: frame.current, direction });
  }

  function move(direction) {
    select((frame.current + direction + count) % count, direction);
  }

  function keyDown(event) {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
    event.preventDefault();
    move(event.key === 'ArrowRight' ? 1 : -1);
  }

  return (
    <div className="fh-portrait-carousel" role="region" aria-roledescription="карусель" aria-label="Руководство факультета"
      data-direction={frame.direction} data-moving={frame.previous !== null ? '' : undefined}
      onPointerEnter={event => { if (event.pointerType === 'mouse') setHovered(true); }}
      onPointerLeave={() => setHovered(false)} onKeyDown={keyDown}
      onFocusCapture={event => {
        if (!event.currentTarget.contains(event.relatedTarget) && event.target.matches(':focus-visible')) setPlaying(false);
      }}>
      <div className="fh-portrait-stage" aria-live={playing ? 'off' : 'polite'}
        onTouchStart={event => {
          const { clientX, clientY } = event.changedTouches[0];
          touchStart.current = { clientX, clientY };
        }}
        onTouchCancel={() => { touchStart.current = null; }}
        onTouchEnd={event => {
          const start = touchStart.current;
          touchStart.current = null;
          if (!start) return;
          const { clientX, clientY } = event.changedTouches[0];
          const distance = clientX - start.clientX;
          if (Math.abs(distance) > 38 && Math.abs(distance) > 1.5 * Math.abs(clientY - start.clientY)) {
            move(distance < 0 ? 1 : -1);
          }
        }}>
        {portraits.map(({ key, image, name, title, url }, index) => {
          const active = index === frame.current;
          const leaving = index === frame.previous;
          return (
            <figure className="fh-hero-photo" key={key} data-state={active ? 'active' : leaving ? 'outgoing' : undefined}
              hidden={!active && !leaving} inert={!active || undefined} aria-hidden={!active || undefined}>
              {(active || leaving) && <img src={image} alt="" data-person={key} width="1086" height="1448"
                decoding="async" fetchPriority={index === 0 ? 'high' : 'auto'} />}
              <figcaption>
                <a href={url}>{name}</a>
                <span>{title}</span>
              </figcaption>
            </figure>
          );
        })}
      </div>
      {count > 1 && (
        <div className="fh-portrait-controls" role="group" aria-label="Управление портретами">
          <button className="fh-portrait-play" type="button" aria-label={playing ? 'Пауза автопрокрутки' : 'Запустить автопрокрутку'}
            onClick={() => setPlaying(value => !value)} data-playing={playing ? '' : undefined}>
            <span aria-hidden="true" />
          </button>
          {portraits.map(({ key, name }, index) => (
            <button className="fh-portrait-dot" key={key} type="button" aria-label={name}
              aria-current={index === frame.current ? 'true' : undefined}
              onClick={() => select(index, index > frame.current ? 1 : -1)}><span aria-hidden="true" /></button>
          ))}
        </div>
      )}
    </div>
  );
}
