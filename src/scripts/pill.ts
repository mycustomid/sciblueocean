// Where / When / Who search pill with popover (desktop) and full-screen sheet (phone).
import { mountCalendar, type Calendar } from './calendar';
import { data, fmtShort, getStay, isMobile, lockScroll, setStay, t, url, withStay, track, $, $$, listingBySlug } from './core';

export function initPill() {
  const root = $<HTMLFormElement>('[data-sp]');
  if (!root) return;
  const panel = $<HTMLElement>('.sp-panel', root)!;
  const secs = $$('[data-sec]', root);
  const segs = $$('[data-seg]', root);
  const calHost = $<HTMLElement>('[data-sp-cal]', root)!;
  const out = $<HTMLOutputElement>('[data-who-n]', root)!;
  const minus = $<HTMLButtonElement>('[data-who-minus]', root)!;
  const plus = $<HTMLButtonElement>('[data-who-plus]', root)!;
  const actionPath = root.dataset.action || url('search/');
  let cal: Calendar | null = null;
  let openSec = '';

  const residenceName = (slug: string) => (slug ? listingBySlug(slug)?.name ?? slug : '');
  function renderValues() {
    const s = getStay();
    const where = $('[data-v="where"]', root)!, when = $('[data-v="when"]', root)!, who = $('[data-v="who"]', root)!;
    const place = s.property ? residenceName(s.property) : t('sp.allResidences');
    // a phone has room for the residence's own name only
    where.textContent = s.property && matchMedia('(max-width: 767px)').matches ? place.replace(/^R[ée]sidence\s+/, '') : place;
    where.classList.toggle('empty', !s.property);
    const dated = s.checkin && s.checkout;
    when.textContent = dated ? `${fmtShort(s.checkin)} – ${fmtShort(s.checkout)}` : s.checkin ? `${fmtShort(s.checkin)} – …` : t('sp.addDates');
    when.classList.toggle('empty', !s.checkin);
    const explicit = new URLSearchParams(location.search).has('guests') || s.checkin || s.property;
    who.textContent = explicit ? (s.guests === 1 ? t('sp.guestsCount1') : t('sp.guestsCountN', { n: s.guests })) : t('sp.addGuests');
    who.classList.toggle('empty', !explicit);
    out.textContent = String(s.guests);
    minus.disabled = s.guests <= 1;
    plus.disabled = s.guests >= data.searchMaxGuests;
    $$('[data-where-opt]', root).forEach((b) => b.setAttribute('aria-checked', String(b.dataset.value === s.property)));
    segs.forEach((b) => {
      const label = $('.sp-label', b)?.textContent || '';
      b.setAttribute('aria-label', `${label}: ${$('.sp-value', b)!.textContent}`);
    });
    $$('[data-sec-val]', root).forEach((v) => {
      const k = v.dataset.secVal!;
      v.textContent = $(`[data-v="${k}"]`, root)!.textContent;
    });
  }

  function show(name: string) {
    openSec = name;
    root.dataset.open = name || '';
    const mobile = isMobile();
    panel.hidden = !name;
    segs.forEach((b) => b.setAttribute('aria-expanded', String(b.dataset.seg === name)));
    secs.forEach((sec) => {
      const on = sec.dataset.sec === name;
      if (on) sec.setAttribute('data-active', ''); else sec.removeAttribute('data-active');
      sec.hidden = !mobile && !on;
    });
    lockScroll(!!name && mobile);
    if (name === 'when' && !cal) {
      const s = getStay();
      cal = mountCalendar({ container: calHost, value: { start: s.checkin, end: s.checkout }, maxNights: 366, onChange: onCal });
    } else if (name === 'when') {
      const s = getStay();
      cal!.set({ start: s.checkin || undefined, end: s.checkout || undefined });
    }
  }
  function close(focusBack = true) {
    const prev = openSec;
    show('');
    if (focusBack && prev) $<HTMLElement>(`[data-seg="${prev}"]`, root)?.focus();
  }

  function onCal(r: { start?: string; end?: string }, final: boolean) {
    setStay({ checkin: r.start ?? '', checkout: r.end ?? '' }, 'pill');
    if (final && !isMobile()) setTimeout(() => show('who'), 150);
  }

  segs.forEach((b) => b.addEventListener('click', () => (openSec === b.dataset.seg && !isMobile() ? close() : show(b.dataset.seg!))));
  $$('[data-sec-h]', root).forEach((b) => b.addEventListener('click', () => show(b.dataset.secH!)));
  $$('[data-where-opt]', root).forEach((b) => b.addEventListener('click', () => {
    setStay({ property: b.dataset.value || '' }, 'pill');
    show('when');
  }));
  minus.addEventListener('click', () => setStay({ guests: Math.max(1, getStay().guests - 1) }, 'pill'));
  plus.addEventListener('click', () => setStay({ guests: Math.min(data.searchMaxGuests, getStay().guests + 1) }, 'pill'));
  $('[data-sp-clear]', root)?.addEventListener('click', () => { setStay({ property: '', checkin: '', checkout: '', guests: 2 }, 'pill'); cal?.set({}); try { history.replaceState(null, '', location.pathname); } catch { /* ignore */ } });
  $('[data-sp-close]', root)?.addEventListener('click', () => close());
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && openSec) { e.preventDefault(); close(); } });
  document.addEventListener('click', (e) => {
    if (!openSec || isMobile()) return;
    if (!e.composedPath().includes(root)) close(false);
  });
  document.addEventListener('bo:stay', (e) => {
    renderValues();
    const s = getStay();
    if (cal && (e as CustomEvent).detail?.source !== 'pill') cal.set({ start: s.checkin || undefined, end: s.checkout || undefined });
  });
  matchMedia('(max-width: 767px)').addEventListener('change', () => openSec && show(openSec));

  root.addEventListener('submit', (e) => {
    const s = getStay();
    track('search', { search_term: s.property || 'all', checkin: s.checkin, checkout: s.checkout, guests: s.guests });
    const same = location.pathname === new URL(actionPath, location.origin).pathname;
    e.preventDefault();
    if (same) { close(false); document.dispatchEvent(new CustomEvent('bo:search-submit')); return; }
    location.href = withStay(actionPath, s);
  });
  // The first visit of the page (not a navigation) never shows a stale popover.
  renderValues();
}
