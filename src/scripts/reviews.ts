// Google reviews block: filled from GET /api/booking/public/google-reviews, hidden unless the service returns real data.
// Nothing is invented here: no data, no block, no rating, no counter.
import { $, $$, esc, locale, t } from './core';

interface GoogleReview { author?: string; author_url?: string; rating?: number; text?: string; relative_time?: string; language?: string }
interface GoogleReviews {
  configured?: boolean;
  rating?: number | null;
  count?: number;
  maps_url?: string;
  reviews?: GoogleReview[];
  attribution?: string;
  /** Set only on the saved copy of the listing: says when it was read. */
  note?: string;
  /** Only the local preview stub ever sets this. */
  sample?: boolean;
}

const https = (u: unknown) => (typeof u === 'string' && /^https:\/\//i.test(u) ? u : '');
const STAR = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m12 2.8 2.8 5.8 6.3.9-4.6 4.4 1.1 6.3L12 17.2l-5.6 3 1.1-6.3L2.9 9.5l6.3-.9L12 2.8Z"/></svg>';
const stars = (n: number) => `<span class="stars" role="img" aria-label="${esc(t('rv.stars', { n }))}">${Array.from({ length: 5 }, (_, i) => `<i class="${i < n ? 'on' : ''}">${STAR}</i>`).join('')}</span>`;
const rate1 = (n: number) => new Intl.NumberFormat(locale, { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(n);
const hue = (s: string) => [...s].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 360, 7);

function card(r: GoogleReview) {
  const name = (r.author || '').trim() || 'Google';
  const url = https(r.author_url);
  const who = url
    ? `<a class="rv-name" href="${esc(url)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(t('rv.profile', { name }))}">${esc(name)}</a>`
    : `<span class="rv-name">${esc(name)}</span>`;
  const n = Math.min(5, Math.max(1, Math.round(r.rating || 0)));
  const text = (r.text || '').trim();
  const langAttr = /^[a-z]{2,3}(-[A-Za-z0-9]+)?$/.test(r.language || '') ? ` lang="${esc(r.language)}"` : '';
  return `<article class="rv-card">
    <header><span class="rv-av" aria-hidden="true" style="--h:${hue(name)}">${esc([...name][0]?.toUpperCase() || 'G')}</span><div>${who}</div></header>
    <div class="rv-meta">${stars(n)}${r.relative_time ? `<span aria-hidden="true">·</span><span>${esc(r.relative_time)}</span>` : ''}</div>
    <p class="rv-text"${langAttr}>${esc(text)}</p>
    <button type="button" class="rv-more" aria-expanded="false" hidden>${esc(t('l.showMore'))}</button>
  </article>`;
}

function wireClamps(root: HTMLElement) {
  $$('.rv-card', root).forEach((c) => {
    const p = $('.rv-text', c)!;
    const b = $<HTMLButtonElement>('.rv-more', c)!;
    b.hidden = p.scrollHeight <= p.clientHeight + 1;
    b.addEventListener('click', () => {
      const open = p.classList.toggle('open');
      b.setAttribute('aria-expanded', String(open));
      b.textContent = open ? t('l.showLess') : t('l.showMore');
    });
  });
}

export async function initReviews() {
  const box = $<HTMLElement>('[data-reviews]');
  if (!box) return;
  let data: GoogleReviews | null = null;
  try {
    const res = await fetch('/api/booking/public/google-reviews?property=' + encodeURIComponent(box.dataset.property || 'miague'), { headers: { Accept: 'application/json' }, credentials: 'omit' });
    data = res.ok ? await res.json() : null;
  } catch { data = null; }
  // Live service not configured (or down): fall back to the reviews saved from the public listing, if any.
  if (!data || data.configured !== true) {
    try { data = box.dataset.snapshot ? (JSON.parse(box.dataset.snapshot) as GoogleReviews) : null; } catch { data = null; }
  }
  if (!data || data.configured !== true) return;
  const reviews = (Array.isArray(data.reviews) ? data.reviews : []).filter((r) => r && typeof r.text === 'string' && r.text.trim()).slice(0, 5);
  const rating = typeof data.rating === 'number' && data.rating >= 1 && data.rating <= 5 ? data.rating : null;
  const count = Number.isFinite(data.count) ? Math.max(0, Math.floor(data.count as number)) : 0;
  if (rating === null || (!reviews.length && !count)) return;
  const total = Math.max(count, reviews.length);
  const totalText = (one: string, many: string) => (total === 1 ? t(one) : t(many, { n: total.toLocaleString(locale) }));

  $('[data-rv-title]', box)!.innerHTML = `<span class="rv-star">${STAR}</span><span>${esc(rate1(rating))}</span><span aria-hidden="true">·</span><span>${esc(totalText('rv.title1', 'rv.title'))}</span>`;
  const grid = $<HTMLElement>('[data-rv-grid]', box)!;
  grid.innerHTML = reviews.map(card).join('');
  grid.hidden = reviews.length === 0;
  const all = $<HTMLAnchorElement>('[data-rv-all]', box)!;
  const maps = https(data.maps_url);
  all.hidden = !maps;
  if (maps) all.href = maps;
  if (data.note) $('[data-rv-sub]', box)!.textContent = data.note;
  $('[data-rv-ribbon]', box)!.hidden = data.sample !== true;
  box.hidden = false;
  wireClamps(box);

  const compact = `<span class="rv-star">${STAR}</span> ${esc(rate1(rating))} · ${esc(totalText('rv.compact1', 'rv.compact'))}`;
  $$('[data-rate]').forEach((a) => {
    a.innerHTML = compact;
    a.hidden = false;
    a.setAttribute('aria-label', `${t('rv.rating', { r: rate1(rating) })}, ${totalText('rv.compact1', 'rv.compact')}`);
  });
  $('[data-nav-reviews]')?.removeAttribute('hidden');
}
