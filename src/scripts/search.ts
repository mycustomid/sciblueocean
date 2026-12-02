// Search results: filters modal, schematic map pins (prices only once dates exist), mobile map toggle.
import { $, $$, cash, data, getStay, openDialog, setStay, t, wireDialog, type Quote } from './core';

export function initSearch() {
  const cards = $$('[data-card]');
  const pins = $$('[data-pin]');
  const split = $('[data-split]')!;
  const dlg = $<HTMLDialogElement>('[data-filters]')!;
  wireDialog(dlg);
  const f = { type: 'all', amenities: new Set<string>(), onlyOpen: false };

  const visible = (card: HTMLElement) => {
    const s = getStay();
    const id = card.dataset.id!;
    const listing = data.listings.find((l) => l.id === id)!;
    if (s.property && listing.slug !== s.property) return false;
    if (f.type !== 'all' && listing.billing !== f.type) return false;
    if (s.guests > listing.maxGuests) return false;
    for (const a of f.amenities) if (!listing.amenities.includes(a)) return false;
    if (f.onlyOpen && card.dataset.state !== 'open') return false;
    return true;
  };
  const filterCount = () => (f.type !== 'all' ? 1 : 0) + (getStay().property ? 1 : 0) + f.amenities.size + (f.onlyOpen ? 1 : 0);
  function apply() {
    let n = 0;
    cards.forEach((c) => {
      const ok = visible(c);
      c.hidden = !ok;
      if (ok) n++;
      const pin = pins.find((p) => p.dataset.pin === c.dataset.id);
      if (pin) pin.hidden = !ok;
    });
    $('[data-count]')!.textContent = n === 1 ? t('search.results1') : t('search.resultsN', { n });
    $('[data-empty]')!.hidden = n > 0;
    const k = filterCount();
    $('[data-filters-label]')!.textContent = k ? t('search.filtersCount', { n: k }) : t('search.filters');
  }

  /* pins show a price only when the quote exists */
  document.addEventListener('bo:card-state', (e) => {
    const { id, quote, status } = (e as CustomEvent<{ id: string; quote?: Quote; status: string }>).detail;
    const pin = pins.find((p) => p.dataset.pin === id);
    const text = pin && $('[data-pin-text]', pin);
    const listing = data.listings.find((l) => l.id === id);
    if (text && listing) text.textContent = status === 'priced' && quote ? cash(quote.total_estimate_xaf) : listing.name.replace('Résidence ', '');
    if (f.onlyOpen) apply();
  });
  pins.forEach((pin) => {
    const card = cards.find((c) => c.dataset.id === pin.dataset.pin);
    pin.addEventListener('mouseenter', () => card?.classList.add('is-hover'));
    pin.addEventListener('mouseleave', () => card?.classList.remove('is-hover'));
    pin.addEventListener('click', () => {
      split.classList.remove('show-map');
      card?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      card?.querySelector<HTMLElement>('a[data-link]:not([aria-hidden])')?.focus();
    });
    card?.addEventListener('mouseenter', () => pin.classList.add('on'));
    card?.addEventListener('mouseleave', () => pin.classList.remove('on'));
  });

  /* mobile map toggle */
  const toggle = $<HTMLButtonElement>('[data-map-toggle]')!;
  toggle.addEventListener('click', () => {
    const on = split.classList.toggle('show-map');
    toggle.setAttribute('aria-pressed', String(on));
    $('[data-map-toggle-label]')!.textContent = on ? t('search.showList') : t('search.showMap');
  });

  /* filters dialog */
  const syncDialog = () => {
    const s = getStay();
    $<HTMLInputElement>(`input[name="f-type"][value="${f.type}"]`, dlg)!.checked = true;
    $<HTMLInputElement>(`input[name="f-res"][value="${s.property}"]`, dlg)!.checked = true;
    $('[data-f-guests]', dlg)!.textContent = String(s.guests);
    $$<HTMLInputElement>('input[name="f-am"]', dlg).forEach((i) => (i.checked = f.amenities.has(i.value)));
    $<HTMLInputElement>('input[name="f-open"]', dlg)!.checked = f.onlyOpen;
  };
  $('[data-open-filters]')!.addEventListener('click', () => { syncDialog(); openDialog(dlg); });
  dlg.addEventListener('change', (e) => {
    const el = e.target as HTMLInputElement;
    if (el.name === 'f-type') f.type = el.value;
    if (el.name === 'f-res') setStay({ property: el.value }, 'filters');
    if (el.name === 'f-am') el.checked ? f.amenities.add(el.value) : f.amenities.delete(el.value);
    if (el.name === 'f-open') f.onlyOpen = el.checked;
    apply();
  });
  $('[data-f-minus]', dlg)!.addEventListener('click', () => { setStay({ guests: Math.max(1, getStay().guests - 1) }, 'filters'); syncDialog(); });
  $('[data-f-plus]', dlg)!.addEventListener('click', () => { setStay({ guests: Math.min(data.searchMaxGuests, getStay().guests + 1) }, 'filters'); syncDialog(); });
  $('[data-apply-filters]', dlg)!.addEventListener('click', () => dlg.close());
  $$('[data-reset-filters]').forEach((b) => b.addEventListener('click', () => { f.type = 'all'; f.amenities.clear(); f.onlyOpen = false; setStay({ property: '', guests: 2 }, 'filters'); syncDialog(); apply(); }));

  document.addEventListener('bo:stay', apply);
  document.addEventListener('bo:search-submit', apply);
  apply();
}
