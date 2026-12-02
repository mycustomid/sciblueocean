// One shared modal that hosts the calendar (listing card, request page, mobile bar).
import { mountCalendar, type Calendar, type Range } from './calendar';
import { getStay, hasDates, openDialog, setStay, t, wireDialog, MAX_NIGHTS, fmtShort, diffDays } from './core';

let dlg: HTMLDialogElement | null = null;
let cal: Calendar | null = null;
let pending: Range = {};
let onDone: ((r: Range) => void) | null = null;

function build() {
  const d = document.createElement('dialog');
  d.className = 'sheet';
  d.setAttribute('aria-labelledby', 'dd-title');
  d.innerHTML = `
    <div class="sheet-h"><button type="button" class="icon-btn" data-close aria-label="${t('sp.close')}"><svg class="icon" viewBox="0 0 24 24"><path d="m6 6 12 12M18 6 6 18"/></svg></button><h2 id="dd-title">${t('sp.pickDates')}</h2><span style="width:40px"></span></div>
    <div class="sheet-b" data-cal-host style="display:grid;justify-items:center"></div>
    <div class="sheet-f"><span data-summary class="quote-msg"></span><button type="button" class="btn btn-primary" data-apply disabled>${t('c.apply')}</button></div>`;
  document.body.appendChild(d);
  wireDialog(d);
  d.style.maxWidth = 'min(820px, calc(100vw - 24px))';
  d.querySelector('[data-apply]')!.addEventListener('click', () => {
    if (pending.start && pending.end) { onDone?.(pending); d.close(); }
  });
  return d;
}

function summary() {
  const s = dlg!.querySelector<HTMLElement>('[data-summary]')!;
  const apply = dlg!.querySelector<HTMLButtonElement>('[data-apply]')!;
  const ok = !!(pending.start && pending.end);
  apply.disabled = !ok;
  s.textContent = ok ? `${fmtShort(pending.start!)} – ${fmtShort(pending.end!)} · ${t(diffDays(pending.start!, pending.end!) === 1 ? 'cal.night' : 'cal.nights', { n: diffDays(pending.start!, pending.end!) })}` : '';
}

/** Opens the calendar dialog; `done` receives the chosen range. */
export function openDatesDialog(initial: Range, done: (r: Range) => void, maxNights = MAX_NIGHTS) {
  dlg ??= build();
  pending = { ...initial };
  onDone = done;
  cal?.destroy();
  cal = mountCalendar({ container: dlg.querySelector<HTMLElement>('[data-cal-host]')!, value: pending, maxNights, onChange: (r) => { pending = r; summary(); } });
  summary();
  openDialog(dlg);
  setTimeout(() => cal?.focusDay(), 30);
}

/** Convenience: apply the chosen range to the shared stay state. */
export function pickStayDates(maxNights = MAX_NIGHTS) {
  const s = getStay();
  openDatesDialog(hasDates(s) ? { start: s.checkin, end: s.checkout } : s.checkin ? { start: s.checkin } : {}, (r) => setStay({ checkin: r.start!, checkout: r.end! }, 'dialog'), maxNights);
}
