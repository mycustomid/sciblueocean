// Listing page: gallery, amenities, share/save, inline calendar, booking card + mobile bar.
import { mountCalendar, type Calendar } from './calendar';
import { pickStayDates } from './dates-dialog';
import { linesHtml } from './quote-ui';
import { $, $$, MAX_NIGHTS, cash, fetchQuote, fmtMedium, fmtShort, getStay, hasDates, isSaved, loadProperties, monthsFor, openDialog, quoteLabel, setStay, t, toast, toggleSaved, track, url, wireDialog, withStay, diffDays, type Property, type Quote } from './core';

export function initListing() {
  const root = $<HTMLElement>('[data-listing-root]');
  if (!root) return;
  const { id = '', slug = '', billing = 'nightly', max = '2', title = '' } = root.dataset;
  const monthly = billing === 'monthly';
  const maxGuests = Number(max);
  const maxNights = monthly ? 366 : MAX_NIGHTS;

  /* gallery + amenities */
  const gal = $<HTMLDialogElement>('[data-gallery]');
  if (gal) {
    wireDialog(gal);
    $$('[data-open-gallery]').forEach((b) => b.addEventListener('click', () => {
      openDialog(gal);
      gal.querySelector(`[data-gal-item="${b.dataset.openGallery}"]`)?.scrollIntoView({ block: 'start' });
    }));
  }
  const am = $<HTMLDialogElement>('[data-amenities]');
  if (am) { wireDialog(am); $('[data-open-amenities]')?.addEventListener('click', () => openDialog(am)); }

  /* share + save */
  $('[data-share]')?.addEventListener('click', async () => {
    const link = location.origin + location.pathname;
    try {
      if (navigator.share) await navigator.share({ title, url: link });
      else { await navigator.clipboard.writeText(link); toast(t('l.linkCopied')); }
    } catch { /* user cancelled */ }
  });
  const save = $<HTMLButtonElement>('[data-save]');
  const paintSave = () => {
    const on = isSaved(id);
    save?.setAttribute('aria-pressed', String(on));
    const label = $('[data-save-label]', save!);
    if (label) label.textContent = on ? t('l.saved') : t('l.save');
  };
  save?.addEventListener('click', () => toggleSaved(id, title));
  document.addEventListener('bo:saved', paintSave);
  paintSave();

  /* mobile photo counter */
  const mtrack = $<HTMLElement>('[data-mtrack]');
  const mcount = $('[data-mcount]');
  mtrack?.addEventListener('scroll', () => {
    const n = mtrack.children.length;
    const i = Math.round(mtrack.scrollLeft / Math.max(mtrack.clientWidth, 1)) + 1;
    if (mcount) mcount.textContent = `${Math.min(i, n)} / ${n}`;
  }, { passive: true });

  /* inline availability calendar */
  const inline = $<HTMLElement>('[data-inline-cal]');
  let cal: Calendar | null = null;
  if (inline) {
    const s = getStay();
    cal = mountCalendar({ container: inline, footer: 'clear', value: { start: s.checkin || undefined, end: s.checkout || undefined }, maxNights, onChange: (r) => setStay({ checkin: r.start ?? '', checkout: r.end ?? '' }, 'inline') });
  }

  /* calendar heading: "Select check-in date" -> "3 nights in Douala" + the date range */
  const calTitle = $('[data-cal-title]');
  const calSub = $('[data-cal-sub]');
  const calHelp = calSub?.textContent ?? '';
  const paintCalTitle = () => {
    if (!calTitle || !calSub) return;
    const s = getStay();
    if (hasDates(s)) {
      const n = monthly ? monthsFor(s.checkin, s.checkout) : diffDays(s.checkin, s.checkout);
      calTitle.textContent = monthly ? (n === 1 ? t('l.calMonth') : t('l.calMonths', { n })) : n === 1 ? t('l.calNight') : t('l.calNights', { n });
      calSub.textContent = `${fmtMedium(s.checkin)} – ${fmtMedium(s.checkout)}`;
    } else {
      calTitle.textContent = s.checkin ? t('l.calSelectOut') : t('l.calSelectIn');
      calSub.textContent = calHelp;
    }
  };
  paintCalTitle();

  /* booking card + mobile bar */
  const card = $<HTMLElement>('[data-book]')!;
  const priceEl = $('[data-bk-price]', card)!;
  const msg = $('[data-bk-msg]', card)!;
  const lines = $('[data-bk-lines]', card)!;
  const cta = $<HTMLAnchorElement>('[data-bk-cta]', card)!;
  const note = $('[data-bk-note]', card)!;
  const fields = $('[data-bk-fields]', card)!;
  const guestsSel = $<HTMLSelectElement>('[data-bk-guests]', card)!;
  const mbPrice = $('[data-mb-price]')!;
  const mbDates = $<HTMLButtonElement>('[data-mb-dates]')!;
  const mbCta = $<HTMLAnchorElement>('[data-mb-cta]')!;
  let prop: Property | null | undefined;
  let turn = 0;

  const state = (): 'open' | 'closed' | 'soon' => {
    const p = prop ?? undefined;
    if (!monthly) return p && !p.enabled ? 'closed' : 'open';
    return p?.enabled ? 'open' : 'soon';
  };
  const target = () => {
    const s = getStay();
    const path = url(monthly ? 'booking/monthly/' : 'booking/');
    const guests = Math.min(s.guests, maxGuests);
    if (monthly) {
      const q = new URLSearchParams({ property: slug });
      if (hasDates(s)) { q.set('checkin', s.checkin); q.set('months', String(monthsFor(s.checkin, s.checkout))); }
      q.set('guests', String(guests));
      return path + '?' + q.toString();
    }
    return withStay(path, { ...s, property: slug, guests });
  };

  function bookingBody(q?: Quote) {
    const s = getStay();
    const dated = hasDates(s);
    $('[data-bf-v="checkin"]', card)!.textContent = s.checkin ? fmtShort(s.checkin) : t('b.addDate');
    $('[data-bf-v="checkout"]', card)!.textContent = s.checkout ? fmtShort(s.checkout) : t('b.addDate');
    $$('[data-bf-v]', card).forEach((el) => el.classList.toggle('empty', !el.textContent || el.textContent === t('b.addDate')));
    guestsSel.value = String(Math.min(s.guests, maxGuests));
    const st = state();
    lines.hidden = true;
    msg.textContent = '';
    msg.classList.remove('err');
    cta.hidden = false; fields.hidden = false; note.hidden = false;
    cta.textContent = t('b.reserve');
    mbCta.hidden = false;
    mbCta.textContent = t('b.reserveShort');
    priceEl.classList.add('empty');
    mbDates.textContent = dated ? `${fmtShort(s.checkin)} – ${fmtShort(s.checkout)}` : t('b.addDates');
    mbPrice.hidden = true; mbDates.classList.add('lead');
    if (st === 'soon') {
      priceEl.textContent = t('b.comingSoon');
      msg.textContent = t('b.notOpen');
      fields.hidden = true; note.hidden = true;
      cta.textContent = t('b.registerInterest'); cta.href = url('monthly/') + '#interest';
      mbCta.textContent = t('b.registerInterest'); mbCta.href = cta.href; mbDates.hidden = true; mbPrice.hidden = false; mbPrice.textContent = t('b.comingSoon');
      return;
    }
    mbDates.hidden = false;
    if (st === 'closed') {
      priceEl.textContent = t('b.closed');
      fields.hidden = true; cta.hidden = true; note.hidden = true; mbCta.hidden = true; mbPrice.hidden = false; mbPrice.textContent = t('b.closed'); mbDates.hidden = true;
      return;
    }
    cta.href = target(); mbCta.href = cta.href;
    if (!dated) { priceEl.textContent = t('b.addDates'); return; }
    if (!monthly && diffDays(s.checkin, s.checkout) > MAX_NIGHTS) { priceEl.textContent = t('cal.maxNights'); msg.textContent = t('cal.maxNights'); msg.classList.add('err'); return; }
    mbPrice.hidden = false; mbDates.classList.remove('lead');
    if (!q) { priceEl.textContent = t('card.checking'); mbPrice.textContent = t('card.checking'); return; }
    if (!q.available) {
      priceEl.textContent = t('b.unavailable'); msg.textContent = t('b.unavailable'); msg.classList.add('err');
      mbPrice.textContent = t('card.unavailable'); cta.hidden = true; mbCta.hidden = true; note.hidden = true;
      return;
    }
    priceEl.classList.remove('empty');
    priceEl.innerHTML = `<strong>${cash(q.total_estimate_xaf)}</strong> <span style="font-size:16px;font-weight:500">${quoteLabel(q)}</span>`;
    mbPrice.innerHTML = `<strong>${cash(q.total_estimate_xaf)}</strong>`;
    mbDates.textContent = `${quoteLabel(q)} · ${fmtShort(q.checkin)} – ${fmtShort(q.checkout)}`;
    lines.innerHTML = linesHtml(q);
    lines.hidden = false;
  }

  async function refresh() {
    const my = ++turn;
    const s = getStay();
    if (state() !== 'open' || !hasDates(s) || (!monthly && diffDays(s.checkin, s.checkout) > MAX_NIGHTS)) { bookingBody(); return; }
    bookingBody();
    try {
      const q = await fetchQuote({ slug, billing: billing as 'nightly' | 'monthly', checkin: s.checkin, checkout: s.checkout, guests: s.guests });
      if (my === turn) { bookingBody(q); track('view_item', { item_id: id, value: q.total_estimate_xaf, currency: 'XAF' }); }
    } catch (e) {
      if (my !== turn) return;
      bookingBody();
      priceEl.textContent = t('card.rateError');
      msg.textContent = (e as Error).message;
      msg.classList.add('err');
    }
  }

  $$('[data-bf]', card).forEach((b) => b.addEventListener('click', () => pickStayDates(maxNights)));
  mbDates.addEventListener('click', () => pickStayDates(maxNights));
  guestsSel.addEventListener('change', () => setStay({ guests: Number(guestsSel.value) }, 'card'));
  const go = (e: Event, a: HTMLAnchorElement) => {
    if (state() !== 'open') return; // plain link to the interest form
    if (!hasDates(getStay())) { e.preventDefault(); pickStayDates(maxNights); return; }
    track('select_item', { item_id: id, item_list_name: 'listing_cta' });
    a.href = target();
  };
  cta.addEventListener('click', (e) => go(e, cta));
  mbCta.addEventListener('click', (e) => go(e, mbCta));
  document.addEventListener('bo:stay', (e) => {
    const s = getStay();
    if ((e as CustomEvent).detail?.source !== 'inline') cal?.set({ start: s.checkin || undefined, end: s.checkout || undefined });
    paintCalTitle();
    void refresh();
  });
  bookingBody();
  void refresh();
  loadProperties().then((list) => { prop = list?.find((p) => p.code === root.dataset.code) ?? null; void refresh(); });
}
