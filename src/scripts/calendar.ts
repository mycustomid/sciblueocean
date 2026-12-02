// Accessible date-range calendar (1 or 2 months). Keyboard: arrows, Home/End, PageUp/PageDown, Enter/Space.
import { addDays, diffDays, fmtLong, fmtMonth, iso, lang, minDate, parse, t } from './core';

export interface Range { start?: string; end?: string }
export interface CalOptions {
  container: HTMLElement;
  value?: Range;
  maxNights?: number;
  /** number of months to show; default 2 on wide screens, 1 on phones */
  months?: number;
  onChange: (range: Range, final: boolean) => void;
}
export interface Calendar { set(v: Range): void; focusDay(): void; destroy(): void }

const monthStart = (s: string) => s.slice(0, 7) + '-01';
const addMonthStart = (s: string, n: number) => {
  const d = parse(s);
  return iso(new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + n, 1)));
};
const weekdayNames = () => {
  const mondayFirst = lang === 'fr';
  const f = new Intl.DateTimeFormat(lang === 'fr' ? 'fr-FR' : 'en-GB', { weekday: 'short', timeZone: 'UTC' });
  // 2024-01-01 is a Monday
  return Array.from({ length: 7 }, (_, i) => f.format(parse(addDays('2024-01-01', (mondayFirst ? i : i - 1)))));
};

export function mountCalendar(opts: CalOptions): Calendar {
  const maxNights = opts.maxNights ?? 366;
  const min = minDate();
  let value: Range = { ...opts.value };
  let view = monthStart(value.start && value.start >= min ? value.start : min);
  let hover = '';
  let focus = value.start ?? min;
  const wide = () => (opts.months ?? (matchMedia('(min-width: 768px)').matches ? 2 : 1));
  const root = document.createElement('div');
  root.className = 'cal';
  root.setAttribute('role', 'group');
  root.setAttribute('aria-label', t('cal.aria'));
  opts.container.replaceChildren(root);
  const names = weekdayNames();
  const mondayFirst = lang === 'fr';

  const disabled = (d: string) => {
    if (d < min) return true;
    if (value.start && !value.end && d > value.start && diffDays(value.start, d) > maxNights) return true;
    return false;
  };

  function monthHtml(first: string, i: number, count: number) {
    const d = parse(first);
    const lead = (d.getUTCDay() + (mondayFirst ? 6 : 0)) % 7;
    const days = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate();
    let cells = '';
    for (let k = 0; k < lead; k++) cells += '<span></span>';
    for (let n = 1; n <= days; n++) {
      const date = first.slice(0, 8) + String(n).padStart(2, '0');
      const isStart = date === value.start, isEnd = date === value.end;
      const rangeEnd = value.end || hover;
      const inRange = !!(value.start && rangeEnd && date > value.start && date < rangeEnd);
      const cls = ['cal-day'];
      if (inRange) cls.push('in-range');
      if (isStart && rangeEnd && rangeEnd > value.start!) cls.push('range-start');
      if (isEnd) cls.push('range-end');
      if (date === min) cls.push('today');
      const label = fmtLong(date) + (isStart ? ', ' + t('cal.checkinDay') : isEnd ? ', ' + t('cal.checkoutDay') : '') + (date < min ? ', ' + t('cal.pastDay') : '');
      cells += `<button type="button" class="${cls.join(' ')}" data-date="${date}" data-d="${n}" aria-label="${label}" aria-pressed="${isStart || isEnd}" tabindex="${date === focus ? 0 : -1}" ${disabled(date) ? 'disabled' : ''}>${n}</button>`;
    }
    const prev = i === 0 ? `<button type="button" class="cal-nav" data-nav="-1" aria-label="${t('cal.prev')}" ${addMonthStart(first, -1) < monthStart(min) ? 'disabled' : ''}><svg class="icon" viewBox="0 0 24 24"><path d="m15 5-7 7 7 7"/></svg></button>` : '<span class="cal-nav spacer"></span>';
    const next = i === count - 1 ? `<button type="button" class="cal-nav" data-nav="1" aria-label="${t('cal.next')}"><svg class="icon" viewBox="0 0 24 24"><path d="m9 5 7 7-7 7"/></svg></button>` : '<span class="cal-nav spacer"></span>';
    return `<div class="cal-month"><div class="cal-head">${prev}<h3 id="cal-h-${first}">${fmtMonth(first)}</h3>${next}</div><div class="cal-grid" role="group" aria-labelledby="cal-h-${first}">${names.map((n) => `<span class="cal-dow" aria-hidden="true">${n}</span>`).join('')}${cells}</div></div>`;
  }

  function foot() {
    if (value.start && value.end) {
      const n = diffDays(value.start, value.end);
      return `<span>${n === 1 ? t('cal.night') : t('cal.nights', { n })}</span><button type="button" data-clear>${t('sp.clear')}</button>`;
    }
    return `<span>${value.start ? t('cal.pickCheckout') : t('cal.pickCheckin')}</span>${value.start ? `<button type="button" data-clear>${t('sp.clear')}</button>` : ''}`;
  }

  function render(keepFocus = false) {
    const had = keepFocus && root.contains(document.activeElement);
    const count = wide();
    let html = '<div class="cal-months">';
    for (let i = 0; i < count; i++) html += monthHtml(addMonthStart(view, i), i, count);
    html += `</div><div class="cal-foot" aria-live="polite">${foot()}</div>`;
    root.innerHTML = html;
    if (had) root.querySelector<HTMLElement>(`[data-date="${focus}"]`)?.focus();
  }

  function paintHover() {
    root.querySelectorAll<HTMLElement>('.cal-day').forEach((b) => {
      const d = b.dataset.date!;
      const end = value.end || hover;
      b.classList.toggle('in-range', !!(value.start && end && d > value.start && d < end));
      b.classList.toggle('range-start', !!(value.start && end && end > value.start && d === value.start));
      b.classList.toggle('range-end', !!(value.end ? d === value.end : (hover && d === hover && value.start && hover > value.start)));
    });
  }

  function pick(d: string) {
    if (disabled(d)) return;
    focus = d;
    if (!value.start || value.end || d <= value.start) {
      value = { start: d };
      hover = '';
      render(true);
      opts.onChange({ ...value }, false);
    } else {
      value = { start: value.start, end: d };
      render(true);
      opts.onChange({ ...value }, true);
    }
  }

  root.addEventListener('click', (e) => {
    const el = e.target as HTMLElement;
    const day = el.closest<HTMLElement>('.cal-day');
    if (day) return pick(day.dataset.date!);
    const nav = el.closest<HTMLElement>('[data-nav]');
    if (nav) { view = addMonthStart(view, Number(nav.dataset.nav)); render(); root.querySelector<HTMLElement>(`[data-nav="${nav.dataset.nav}"]:not(:disabled)`)?.focus(); return; }
    if (el.closest('[data-clear]')) { value = {}; hover = ''; render(); opts.onChange({}, false); }
  });
  root.addEventListener('mouseover', (e) => {
    const day = (e.target as HTMLElement).closest<HTMLElement>('.cal-day');
    if (!day || day.hasAttribute('disabled') || !value.start || value.end) return;
    hover = day.dataset.date!;
    paintHover();
  });
  root.addEventListener('mouseleave', () => { if (hover) { hover = ''; paintHover(); } });
  root.addEventListener('keydown', (e) => {
    const day = (e.target as HTMLElement).closest<HTMLElement>('.cal-day');
    if (!day) return;
    let next = focus;
    const k = e.key;
    if (k === 'ArrowRight') next = addDays(focus, 1);
    else if (k === 'ArrowLeft') next = addDays(focus, -1);
    else if (k === 'ArrowDown') next = addDays(focus, 7);
    else if (k === 'ArrowUp') next = addDays(focus, -7);
    else if (k === 'Home') next = addDays(focus, -((parse(focus).getUTCDay() + (mondayFirst ? 6 : 0)) % 7));
    else if (k === 'End') next = addDays(focus, 6 - ((parse(focus).getUTCDay() + (mondayFirst ? 6 : 0)) % 7));
    else if (k === 'PageDown' || k === 'PageUp') {
      const d = parse(focus);
      next = iso(new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + (k === 'PageDown' ? 1 : -1), Math.min(d.getUTCDate(), 28))));
    } else return;
    e.preventDefault();
    if (next < min) next = min;
    focus = next;
    const first = monthStart(next);
    const last = addMonthStart(view, wide() - 1);
    if (first < view || first > last) view = first < view ? first : addMonthStart(first, -(wide() - 1));
    if (hover && value.start && !value.end) hover = next > value.start ? next : '';
    render(true);
  });
  const mq = matchMedia('(min-width: 768px)');
  const onMq = () => render();
  if (opts.months === undefined) mq.addEventListener('change', onMq);

  render();
  return {
    set(v) {
      value = { ...v };
      if (v.start) { focus = v.start; if (monthStart(v.start) < view || monthStart(v.start) > addMonthStart(view, wide() - 1)) view = monthStart(v.start); }
      render();
    },
    focusDay() { root.querySelector<HTMLElement>('.cal-day[tabindex="0"]:not(:disabled)')?.focus(); },
    destroy() { mq.removeEventListener('change', onMq); root.remove(); },
  };
}
