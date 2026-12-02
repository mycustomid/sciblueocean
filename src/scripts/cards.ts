// Listing cards: photo carousel, save heart, live price, owner-switch state.
import { $, $$, MAX_NIGHTS, cash, fetchQuote, getStay, hasDates, isSaved, loadProperties, listingById, quoteLabel, t, toggleSaved, track, url, withStay, diffDays, type Quote, type Property } from './core';

export type CardState = 'open' | 'closed' | 'soon';
let props: Property[] | null = null;

const stateFor = (card: HTMLElement): CardState => {
  const code = card.dataset.code!;
  const p = props?.find((x) => x.code === code);
  if (card.dataset.billing === 'nightly') return p && !p.enabled ? 'closed' : 'open';
  return p?.enabled ? 'open' : 'soon';
};

function setBadge(card: HTMLElement, state: CardState) {
  const badge = $('[data-badge]', card);
  if (!badge) return;
  badge.textContent = state === 'soon' ? t('card.comingSoon') : state === 'closed' ? t('card.closed') : card.dataset.billing === 'monthly' ? t('card.monthlyOpen') : t('card.openNow');
}

function priceHtml(q: Quote) {
  return `<strong>${cash(q.total_estimate_xaf)}</strong> ${quoteLabel(q)}<small>${t('card.finalByTeam')}</small>`;
}

const serial = new WeakMap<HTMLElement, number>();
export async function refreshCard(card: HTMLElement) {
  const price = $('[data-price]', card)!;
  const state = stateFor(card);
  card.dataset.state = state;
  card.classList.toggle('is-soon', state === 'soon');
  setBadge(card, state);
  const stay = getStay();
  const link = $<HTMLAnchorElement>('a[data-link]', card);
  const turn = (serial.get(card) ?? 0) + 1;
  serial.set(card, turn);
  const emit = (quote?: Quote, status = '') => document.dispatchEvent(new CustomEvent('bo:card-state', { detail: { id: card.dataset.id, state, quote, status } }));
  card.classList.remove('is-unavailable');
  if (link) {
    $$('a[data-link]', card).forEach((a) => (a.href = withStay(url(card.dataset.path!), stay)));
  }
  price.classList.add('empty');
  if (state === 'soon') { price.textContent = t('card.comingSoon') + ' · ' + t('card.interest'); emit(undefined, 'soon'); return; }
  if (state === 'closed') { price.textContent = t('card.closed'); card.classList.add('is-unavailable'); emit(undefined, 'closed'); return; }
  if (!hasDates(stay)) { price.textContent = t('card.addDates'); emit(undefined, 'nodates'); return; }
  const max = Number(card.dataset.max || 2);
  if (stay.guests > max) { price.textContent = t('card.tooManyGuests', { n: max }); card.classList.add('is-unavailable'); emit(undefined, 'guests'); return; }
  if (card.dataset.billing === 'nightly' && diffDays(stay.checkin, stay.checkout) > MAX_NIGHTS) { price.textContent = t('cal.maxNights'); emit(undefined, 'long'); return; }
  price.textContent = t('card.checking');
  try {
    const q = await fetchQuote({ slug: card.dataset.slug!, billing: card.dataset.billing as 'nightly' | 'monthly', checkin: stay.checkin, checkout: stay.checkout, guests: stay.guests });
    if (serial.get(card) !== turn) return;
    if (!q.available || q.booking_enabled === false) {
      price.textContent = q.booking_enabled === false ? t('card.closed') : t('card.unavailable');
      card.classList.add('is-unavailable');
      emit(q, 'unavailable');
      return;
    }
    price.classList.remove('empty');
    price.innerHTML = priceHtml(q);
    emit(q, 'priced');
  } catch {
    if (serial.get(card) !== turn) return;
    price.textContent = t('card.rateError');
    emit(undefined, 'error');
  }
}

function wireCarousel(card: HTMLElement) {
  const track = $<HTMLElement>('[data-track]', card);
  if (!track) return;
  const slides = track.children.length;
  const dots = $('[data-dots]', card);
  const prev = $<HTMLButtonElement>('[data-prev]', card), next = $<HTMLButtonElement>('[data-next]', card);
  const idx = () => Math.round(track.scrollLeft / Math.max(track.clientWidth, 1));
  const sync = () => {
    const i = idx();
    dots?.querySelectorAll('i').forEach((d, k) => d.classList.toggle('on', k === i));
    if (prev) prev.disabled = i <= 0;
    if (next) next.disabled = i >= slides - 1;
  };
  track.addEventListener('scroll', () => requestAnimationFrame(sync), { passive: true });
  prev?.addEventListener('click', (e) => { e.preventDefault(); track.scrollBy({ left: -track.clientWidth, behavior: 'smooth' }); });
  next?.addEventListener('click', (e) => { e.preventDefault(); track.scrollBy({ left: track.clientWidth, behavior: 'smooth' }); });
  sync();
}

function wireHeart(card: HTMLElement) {
  const heart = $<HTMLButtonElement>('[data-heart]', card);
  if (!heart) return;
  const paint = () => {
    const on = isSaved(card.dataset.id!);
    heart.setAttribute('aria-pressed', String(on));
    heart.setAttribute('aria-label', on ? t('card.unsave') : t('card.save'));
  };
  heart.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); toggleSaved(card.dataset.id!, listingById(card.dataset.id!)?.title); });
  document.addEventListener('bo:saved', paint);
  paint();
}

export function initCards() {
  const cards = $$('[data-card]');
  if (!cards.length) return;
  cards.forEach((card) => { wireCarousel(card); wireHeart(card); $$('a[data-link]', card).forEach((a) => a.addEventListener('click', () => track('select_item', { item_id: card.dataset.id, item_list_name: document.body.dataset.page }))); });
  const refreshAll = () => cards.forEach((c) => void refreshCard(c));
  refreshAll();
  loadProperties().then((p) => { props = p; refreshAll(); });
  document.addEventListener('bo:stay', refreshAll);
  // marketing: one view_item_list per page load
  track('view_item_list', { item_list_name: document.body.dataset.page, items: cards.map((c, i) => ({ item_id: c.dataset.id, index: i })) });
}
