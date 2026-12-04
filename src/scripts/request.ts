// Request-to-book (nightly): same endpoints and reference flow as the previous booking form.
import { pickStayDates } from './dates-dialog';
import { linesHtml } from './quote-ui';
import { $, $$, MAX_NIGHTS, api, cash, esc, fetchQuote, fmtShort, getStay, hasDates, setStay, t, toast, track, url, withStay, diffDays, type Quote } from './core';

function saveGuestContext(reference: string, email: string) {
  try { sessionStorage.setItem('bo_guest_context', JSON.stringify({ reference, email, expires: Date.now() + 600000 })); } catch { /* ignore */ }
}

export function initRequest() {
  const root = $<HTMLElement>('[data-rq]');
  if (!root) return;
  const slug = root.dataset.slug!;
  const max = Number(root.dataset.max || 2);
  const form = $<HTMLFormElement>('[data-rq-form]')!;
  const submit = $<HTMLButtonElement>('[data-rq-submit]')!;
  const result = $('[data-rq-result]')!;
  const done = $('[data-rq-done]')!;
  const lines = $('[data-rq-lines]')!;
  const datesEl = $('[data-rq-dates]')!;
  const sumDates = $('[data-rq-sumdates]')!;
  const guestsSel = $<HTMLSelectElement>('[data-rq-guests]')!;
  let quote: Quote | null = null;
  let turn = 0, busy = false, saved = false;
  let attempt: { id: string; fingerprint: string } | null = null;

  const sync = () => { submit.disabled = busy || saved || !quote || !quote.available; };
  const showError = (msg: string) => { result.classList.add('error'); result.textContent = msg; };
  const clearResult = () => { result.classList.remove('error'); result.textContent = ''; };

  async function refresh() {
    const my = ++turn;
    const s = getStay();
    const dated = hasDates(s);
    datesEl.textContent = dated ? `${fmtShort(s.checkin)} – ${fmtShort(s.checkout)}` : t('b.addDates');
    sumDates.textContent = dated ? `${fmtShort(s.checkin)} – ${fmtShort(s.checkout)} · ${s.guests === 1 ? t('b.guests1') : t('b.guestsN', { n: Math.min(s.guests, max) })}` : '';
    guestsSel.value = String(Math.min(s.guests, max));
    quote = null;
    sync();
    if (!dated || diffDays(s.checkin, s.checkout) > MAX_NIGHTS) { lines.innerHTML = `<p class="quote-msg">${t(dated ? 'cal.maxNights' : 'r.pickDates')}</p>`; return; }
    lines.innerHTML = `<p class="quote-msg">${t('card.checking')}</p>`;
    try {
      const q = await fetchQuote({ slug, billing: 'nightly', checkin: s.checkin, checkout: s.checkout, guests: Math.min(s.guests, max) });
      if (my !== turn) return;
      quote = q;
      if (!q.available || q.booking_enabled === false) { lines.innerHTML = `<p class="quote-msg err">${q.booking_enabled === false ? t('b.closed') : t('b.unavailable')}</p>`; sync(); return; }
      lines.innerHTML = linesHtml(q);
      track('begin_checkout', { item_id: 'miague-studio', value: q.total_estimate_xaf, currency: 'XAF' });
    } catch (e) {
      if (my !== turn) return;
      lines.innerHTML = `<p class="quote-msg err">${esc((e as Error).message)}</p>`;
    }
    sync();
  }

  $$('[data-rq-edit]').forEach((b) => b.addEventListener('click', () => pickStayDates(MAX_NIGHTS)));
  guestsSel.addEventListener('change', () => setStay({ guests: Number(guestsSel.value) }, 'request'));
  document.addEventListener('bo:stay', () => {
    const back = $<HTMLAnchorElement>('[data-rq-back]');
    if (back) back.href = withStay(url('stays/miague/'), { ...getStay(), property: 'miague' });
    void refresh();
  });
  form.addEventListener('input', () => { if (saved) { saved = false; done.hidden = true; } clearResult(); sync(); });
  $('[data-rq-back]')?.setAttribute('href', withStay(url('stays/miague/'), { ...getStay(), property: 'miague' }));

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (busy || saved) return;
    busy = true; sync(); clearResult();
    try {
      const s = getStay();
      if (!hasDates(s) || diffDays(s.checkin, s.checkout) > MAX_NIGHTS) throw new Error(t('r.datesNeeded'));
      const f = form.elements;
      const val = (n: string) => (f.namedItem(n) as HTMLInputElement).value.trim();
      if (!form.reportValidity()) { busy = false; sync(); return; }
      if (!(f.namedItem('ack') as HTMLInputElement).checked) throw new Error(t('r.ackNeeded'));
      const body = { property: slug, checkin: s.checkin, checkout: s.checkout, guests: Math.min(s.guests, max), guest: val('guest'), email: val('email'), phone: val('phone') };
      const fingerprint = JSON.stringify(body);
      if (!attempt || attempt.fingerprint !== fingerprint) attempt = { id: crypto.randomUUID(), fingerprint };
      submit.textContent = t('r.sending');
      const live = await api<Quote>('/public/quote?' + new URLSearchParams({ property: slug, checkin: body.checkin, checkout: body.checkout, guests: String(body.guests) }));
      if (!live.available) { quote = live; throw new Error(t('b.unavailable')); }
      const answer = await api<{ reference: string; estimate_xaf: number }>('/public/request', { method: 'POST', body: JSON.stringify({ ...body, request_id: attempt.id }) });
      saveGuestContext(answer.reference, body.email);
      saved = true;
      track('generate_lead', { item_id: 'miague-studio', value: answer.estimate_xaf, currency: 'XAF' });
      done.hidden = false;
      done.innerHTML = `<h2>${t('r.sent')}</h2>
        <p style="color:var(--color-ink)">${t('r.reference')}: <code>${esc(answer.reference)}</code></p>
        <p>${t('r.pending')} · ${esc(fmtShort(body.checkin))} – ${esc(fmtShort(body.checkout))} · ${t('r.indicative')}: ${cash(answer.estimate_xaf)}</p>
        <p>${t('r.after')}</p>
        <div class="row"><a class="btn btn-primary" href="${url('manage/?reference=' + encodeURIComponent(answer.reference) + '&email=' + encodeURIComponent(body.email))}">${t('r.track')}</a>
        <button type="button" class="btn btn-line" data-copy="${esc(answer.reference)}">${t('r.copy')}</button>
        <button type="button" class="btn btn-line" onclick="window.print()">${t('r.print')}</button></div>`;
      form.hidden = true;
      $('[data-rq-trip]')!.hidden = true;
      $$('[data-journey] li').forEach((li, i) => { li.classList.toggle('done', i < 2); li.classList.toggle('now', i === 2); if (i === 2) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current'); });
      done.scrollIntoView({ behavior: 'smooth', block: 'center' });
      done.querySelector<HTMLElement>('h2')?.setAttribute('tabindex', '-1');
      done.querySelector<HTMLElement>('h2')?.focus();
    } catch (err) {
      showError((err as Error).message);
    } finally {
      busy = false; submit.textContent = t('r.submit'); sync();
    }
  });
  done.addEventListener('click', async (e) => {
    const b = (e.target as HTMLElement).closest<HTMLElement>('[data-copy]');
    if (!b) return;
    try { await navigator.clipboard.writeText(b.dataset.copy!); toast(t('r.copied')); } catch { b.textContent = b.dataset.copy!; }
  });
  void refresh();
  if (!hasDates(getStay())) pickStayDates(MAX_NIGHTS);
}
