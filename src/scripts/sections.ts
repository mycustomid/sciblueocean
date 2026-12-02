// Listing page: lazy Google map, sticky section nav with scroll spy.
import { $, $$ } from './core';

/** The map iframe is the only third-party request on the page and it starts only when the visitor is about to see it. */
function initMap() {
  const box = $<HTMLElement>('[data-map-embed]');
  const frame = box?.querySelector('iframe');
  const src = box?.dataset.src;
  if (!box || !frame || !src) return;
  frame.addEventListener('load', () => { if (frame.getAttribute('src')) box.classList.add('is-loaded'); });
  const load = () => { if (!frame.getAttribute('src')) frame.setAttribute('src', src); };
  if (!('IntersectionObserver' in window)) { load(); return; }
  const io = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) { load(); io.disconnect(); }
  }, { rootMargin: '300px 0px' });
  io.observe(box);
}

function initNav() {
  const nav = $<HTMLElement>('[data-sections-nav]');
  const sentinel = $<HTMLElement>('[data-nav-sentinel]');
  if (!nav || !sentinel) return;
  const hdrH = () => parseInt(getComputedStyle(document.documentElement).getPropertyValue('--hdr-h'), 10) || 80;
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(([e]) => {
      nav.classList.toggle('is-stuck', !e.isIntersecting && e.boundingClientRect.top < hdrH());
    }, { rootMargin: `-${hdrH()}px 0px 0px 0px` }).observe(sentinel);
  }
  const links = $$<HTMLAnchorElement>('a[data-sec]', nav);
  let queued = false;
  const spy = () => {
    queued = false;
    if (!nav.classList.contains('is-stuck')) { links.forEach((a) => a.removeAttribute('aria-current')); return; }
    const line = hdrH() + 120;
    let current = '';
    for (const a of links) {
      const el = document.getElementById(a.dataset.sec!);
      if (el && !el.hidden && el.getBoundingClientRect().top <= line) current = a.dataset.sec!;
    }
    links.forEach((a) => (a.dataset.sec === current ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current')));
  };
  addEventListener('scroll', () => { if (!queued) { queued = true; requestAnimationFrame(spy); } }, { passive: true });
}

export function initSections() {
  initMap();
  initNav();
}
