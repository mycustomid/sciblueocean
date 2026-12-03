// Shared client helpers: strings, dates, stay state, quote API, saved stays, data layer.
export type Lang = 'fr' | 'en';

export interface ListingData {
  id: string;
  slug: string;
  code: string;
  billing: 'nightly' | 'monthly';
  maxGuests: number;
  amenities: string[];
  name: string;
  title: string;
  path: string;
  photo: string;
  rooms: number;
}
export interface BoData {
  lang: Lang;
  strings: Record<string, string>;
  listings: ListingData[];
  searchMaxGuests: number;
  page: string;
}

const node = document.getElementById('bo-data');
export const data: BoData = node ? JSON.parse(node.textContent || '{}') : ({ lang: 'fr', strings: {}, listings: [], searchMaxGuests: 6, page: '' } as BoData);
export const lang: Lang = data.lang === 'en' ? 'en' : 'fr';
export const base = lang === 'fr' ? '/experience/' : '/experience/en/';
export const url = (path: string) => base + path;
export const locale = lang === 'fr' ? 'fr-FR' : 'en-GB';

export const t = (key: string, vars?: Record<string, string | number>): string => {
  let s = data.strings[key] ?? key;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(String(v));
  return s;
};

export const $ = <T extends HTMLElement = HTMLElement>(sel: string, root: ParentNode = document) => root.querySelector<T>(sel);
export const $$ = <T extends HTMLElement = HTMLElement>(sel: string, root: ParentNode = document) => [...root.querySelectorAll<T>(sel)];
export const esc = (s: unknown) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c] as string);

/* ------------------------------------------------------------------ data layer */
declare global {
  interface Window {
    dataLayer?: unknown[];
    BOPublicError?: (message: string, status: number) => string;
  }
}
/** Pushes a marketing event. No tracking id and no tag manager is loaded here. */
export function track(event: string, params: Record<string, unknown> = {}) {
  window.dataLayer = window.dataLayer || [];
  window.dataLayer.push({ event, site: 'sciblueocean', language: lang, ...params });
}

/* ------------------------------------------------------------------ dates */
export const iso = (d: Date) => d.toISOString().slice(0, 10);
export const parse = (s: string) => new Date(s + 'T00:00:00Z');
export const addDays = (s: string, n: number) => iso(new Date(parse(s).getTime() + n * 86400000));
export const diffDays = (a: string, b: string) => Math.round((parse(b).getTime() - parse(a).getTime()) / 86400000);
export const isIso = (s: unknown): s is string => typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(parse(s).getTime());
export function addMonths(s: string, months: number) {
  const d = parse(s);
  const day = d.getUTCDate();
  const target = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + months, 1));
  const last = new Date(Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0)).getUTCDate();
  target.setUTCDate(Math.min(day, last));
  return iso(target);
}
/** Earliest bookable day: never before the server's UTC "today". */
export function minDate() {
  const now = new Date();
  const local = iso(new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())));
  const utc = iso(now);
  return local > utc ? local : utc;
}
export const MAX_NIGHTS = 180;
export function validRange(a?: string, b?: string, maxNights = 366) {
  if (!isIso(a) || !isIso(b)) return false;
  const n = diffDays(a, b);
  return n >= 1 && n <= maxNights && a >= minDate();
}
export function monthsFor(checkin: string, checkout: string) {
  for (let m = 1; m <= 12; m++) if (addMonths(checkin, m) >= checkout) return m;
  return 12;
}
const fmt = (opts: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat(locale, { timeZone: 'UTC', ...opts });
export const fmtShort = (s: string) => fmt({ day: 'numeric', month: 'short' }).format(parse(s));
export const fmtMedium = (s: string) => fmt({ day: 'numeric', month: 'short', year: 'numeric' }).format(parse(s));
export const fmtLong = (s: string) => fmt({ weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).format(parse(s));
export const fmtMonth = (s: string) => fmt({ month: 'long', year: 'numeric' }).format(parse(s));
export const cash = (n: number | string) => `${Number(n || 0).toLocaleString(lang === 'fr' ? 'fr-FR' : 'en-US')} FCFA`;

/* ------------------------------------------------------------------ stay state (URL first, then session) */
export interface Stay {
  property: string; // '' = all residences
  checkin: string;
  checkout: string;
  guests: number;
}
const KEY = 'bo_stay_v2';
export function readStay(): Stay {
  const p = new URLSearchParams(location.search);
  let saved: Partial<Stay> = {};
  try { saved = JSON.parse(sessionStorage.getItem(KEY) || '{}'); } catch { /* storage unavailable */ }
  const hasUrl = p.has('checkin') || p.has('checkout') || p.has('guests') || p.has('property');
  const src: Partial<Stay> = hasUrl
    ? { property: p.get('property') || '', checkin: p.get('checkin') || '', checkout: p.get('checkout') || '', guests: Number(p.get('guests')) || undefined }
    : saved;
  const stay: Stay = {
    property: ['miague', 'ebene', 'amara'].includes(String(src.property)) ? String(src.property) : '',
    checkin: isIso(src.checkin) ? src.checkin : '',
    checkout: isIso(src.checkout) ? src.checkout : '',
    guests: Math.min(Math.max(Math.floor(Number(src.guests) || 2), 1), data.searchMaxGuests || 6),
  };
  if (stay.checkin && stay.checkin < minDate()) { stay.checkin = ''; stay.checkout = ''; }
  if (stay.checkin && stay.checkout && stay.checkout <= stay.checkin) stay.checkout = '';
  return stay;
}
export function stayParams(s: Stay, extra: Record<string, string | number> = {}) {
  const p = new URLSearchParams();
  if (s.property) p.set('property', s.property);
  if (s.checkin) p.set('checkin', s.checkin);
  if (s.checkout) p.set('checkout', s.checkout);
  if (s.checkin || s.checkout || s.property) p.set('guests', String(s.guests));
  for (const [k, v] of Object.entries(extra)) p.set(k, String(v));
  return p.toString();
}
export const withStay = (path: string, s: Stay, extra: Record<string, string | number> = {}) => {
  const q = stayParams(s, extra);
  return path + (q ? '?' + q : '');
};
let current: Stay | null = null;
export const getStay = () => (current ??= readStay());
export function setStay(patch: Partial<Stay>, source = 'app') {
  current = { ...getStay(), ...patch };
  if (current.checkin && current.checkout && current.checkout <= current.checkin) current.checkout = '';
  try { sessionStorage.setItem(KEY, JSON.stringify(current)); } catch { /* ignore */ }
  const q = stayParams(current);
  try { history.replaceState(null, '', location.pathname + (q ? '?' + q : '') + location.hash); } catch { /* ignore */ }
  document.dispatchEvent(new CustomEvent('bo:stay', { detail: { stay: current, source } }));
  return current;
}
export const hasDates = (s: Stay) => validRange(s.checkin, s.checkout);

/* ------------------------------------------------------------------ API */
const publicErrors: Record<string, [string, string]> = {
  'A valid phone number is required': ['Veuillez saisir un numéro de téléphone valide, avec l’indicatif du pays.', 'Please enter a valid phone number, including the country code.'],
  'Valid guest name and email required': ['Veuillez saisir un nom et une adresse e-mail valides.', 'Please enter a valid name and email address.'],
  'Valid guest name and email are required': ['Veuillez saisir un nom et une adresse e-mail valides.', 'Please enter a valid name and email address.'],
  'Invalid check-in/check-out date format': ['Veuillez saisir des dates valides.', 'Please enter valid dates.'],
  'Dates must be YYYY-MM-DD': ['Veuillez saisir des dates valides.', 'Please enter valid dates.'],
  'Check-in date cannot be in the past': ['La date d’arrivée ne peut pas être passée.', 'The check-in date cannot be in the past.'],
  'Choose a stay of 1 to 180 nights': ['Choisissez un séjour de 1 à 180 nuits.', 'Choose a stay of 1 to 180 nights.'],
  'Guests must be an integer': ['Choisissez un nombre entier de voyageurs.', 'Choose a whole number of guests.'],
  'Miague studios accommodate 1 or 2 guests': ['L’appartement accueille 1 ou 2 voyageurs.', 'The apartment accommodates 1 or 2 guests.'],
  'Monthly residences accept 1 or 2 guests': ['Les résidences mensuelles accueillent 1 ou 2 voyageurs.', 'Monthly residences accept 1 or 2 guests.'],
  'Choose a stay of 1 to 12 months': ['Choisissez une durée de 1 à 12 mois.', 'Choose a stay of 1 to 12 months.'],
  'Booking is currently closed for this residence': ['Les réservations sont actuellement fermées pour cette résidence.', 'Booking is currently closed for this residence.'],
  'This residence is not accepting requests yet': ['Cette résidence n’accepte pas encore de demandes.', 'This residence is not accepting requests yet.'],
  'Too many requests': ['Trop de demandes. Veuillez réessayer plus tard.', 'Too many requests. Please try again later.'],
  'Request identifier already used for different booking details': ['Les détails ont changé. Vérifiez-les avant de réessayer.', 'Your details have changed. Check them before retrying.'],
};
export function publicError(message: string, status: number) {
  const known = publicErrors[message];
  if (known) return known[lang === 'fr' ? 0 : 1];
  if (status === 429) return lang === 'fr' ? 'Trop de demandes. Veuillez réessayer plus tard.' : 'Too many requests. Please try again later.';
  if (status >= 400 && status < 500) return lang === 'fr' ? 'Vérifiez les informations saisies et réessayez.' : 'Check the information entered and try again.';
  return t('c.error');
}
export async function api<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch('/api/booking' + path, { credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, cache: 'no-store', ...init });
  } catch { throw new Error(t('js.error')); }
  let body: any;
  try { body = await res.json(); } catch { throw new Error(t('js.error')); }
  if (!res.ok) throw new Error(publicError(body?.error, res.status));
  return body as T;
}

export interface Property { code: string; name: string; enabled: boolean; units: number; billing: 'nightly' | 'monthly' }
let propsPromise: Promise<Property[] | null> | null = null;
/** Public properties (owner switches). null when the service is unreachable: pages keep their static fallback. */
export function loadProperties() {
  propsPromise ??= fetch('/api/booking/public/properties', { headers: { Accept: 'application/json' }, cache: 'no-store' })
    .then((r) => (r.ok ? r.json() : null))
    .then((j) => (j?.properties as Property[]) ?? null)
    .catch(() => null);
  return propsPromise;
}

export interface Quote {
  property: string;
  billing?: 'monthly';
  checkin: string;
  checkout: string;
  nights: number;
  months?: number;
  guests: number;
  nightly_rates?: { date: string; rate_xaf: number }[];
  monthly_rate_xaf?: number;
  subtotal_xaf: number;
  mandatory_fees_xaf?: number;
  configured_tax_xaf?: number;
  tax_status?: string;
  total_estimate_xaf: number;
  available: boolean;
  available_rooms: number;
  room_count: number;
  booking_enabled?: boolean;
  final_total_confirmed?: boolean;
}
export interface QuoteArgs { slug: string; billing: 'nightly' | 'monthly'; checkin: string; checkout: string; guests: number }
const quotes = new Map<string, Promise<Quote>>();
export function fetchQuote(a: QuoteArgs): Promise<Quote> {
  const guests = Math.min(Math.max(a.guests, 1), 2);
  const params: Record<string, string> = { property: a.slug, checkin: a.checkin, guests: String(guests) };
  if (a.billing === 'monthly') params.months = String(monthsFor(a.checkin, a.checkout));
  else params.checkout = a.checkout;
  const key = new URLSearchParams(params).toString();
  let hit = quotes.get(key);
  if (!hit) {
    hit = api<Quote>('/public/quote?' + key);
    hit.catch(() => quotes.delete(key));
    quotes.set(key, hit);
  }
  return hit;
}

/* ------------------------------------------------------------------ saved stays */
const SAVED = 'bo_saved_v2';
export function savedIds(): string[] {
  try { const v = JSON.parse(localStorage.getItem(SAVED) || '[]'); return Array.isArray(v) ? v.filter((x) => typeof x === 'string') : []; } catch { return []; }
}
export const isSaved = (id: string) => savedIds().includes(id);
export function toggleSaved(id: string, listingName = '') {
  const list = savedIds();
  const on = !list.includes(id);
  const next = on ? [...list, id] : list.filter((x) => x !== id);
  try { localStorage.setItem(SAVED, JSON.stringify(next)); } catch { /* ignore */ }
  document.dispatchEvent(new CustomEvent('bo:saved', { detail: { id, on } }));
  if (on) track('add_to_wishlist', { item_id: id, item_name: listingName });
  toast(on ? t('c.saved') : t('c.unsaved'));
  return on;
}

/* ------------------------------------------------------------------ toast + modal helpers */
let toastTimer: number | undefined;
export function toast(message: string) {
  const el = document.getElementById('bo-toast');
  if (!el) return;
  el.textContent = message;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => (el.hidden = true), 3200);
}
export function lockScroll(on: boolean) { document.body.classList.toggle('no-scroll', on); }
export const isMobile = () => matchMedia('(max-width: 767px)').matches;
export function openDialog(d: HTMLDialogElement) {
  if (!d.open) d.showModal();
  lockScroll(true);
}
export function wireDialog(d: HTMLDialogElement) {
  d.addEventListener('close', () => lockScroll(document.querySelector('dialog[open]') !== null));
  d.addEventListener('click', (e) => { if (e.target === d) d.close(); });
  d.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => d.close()));
  // Keep Tab inside the dialog (wraps instead of leaving to the browser UI).
  d.addEventListener('keydown', (e) => {
    if (e.key !== 'Tab') return;
    const items = [...d.querySelectorAll<HTMLElement>('button:not([disabled]),[href],input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])')].filter((el) => el.offsetParent !== null || el === document.activeElement);
    if (!items.length) return;
    const first = items[0], last = items[items.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });
}
export const listingById = (id: string) => data.listings.find((l) => l.id === id);
export const listingBySlug = (slug: string) => data.listings.find((l) => l.slug === slug);

/** Total shown on cards and the booking card: indicative until the server says otherwise. */
export function quoteLabel(q: Quote) {
  if (q.billing === 'monthly') return q.months === 1 ? t('card.forMonth') : t('card.forMonths', { n: q.months ?? 1 });
  return q.nights === 1 ? t('card.forNight') : t('card.forNights', { n: q.nights });
}
