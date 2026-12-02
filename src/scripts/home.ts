// Home / stays grid: chip filters (type, residence, saved) and the result counter.
import { $, $$, isSaved, t } from './core';

export function initChips() {
  const chips = $$('[data-chip]');
  const cards = $$('[data-card]');
  const count = $('[data-home-count]');
  const empty = $('[data-empty]');
  let current = 'all';
  const match = (card: HTMLElement) => {
    if (current === 'all') return true;
    if (current === 'saved') return isSaved(card.dataset.id!);
    if (current.startsWith('res:')) return card.dataset.slug === current.slice(4);
    return card.dataset.billing === current;
  };
  const apply = () => {
    let n = 0;
    cards.forEach((c) => { const ok = match(c); c.hidden = !ok; if (ok) n++; });
    chips.forEach((c) => c.setAttribute('aria-pressed', String(c.dataset.chip === current)));
    if (count) count.textContent = n === 1 ? t('home.count1') : t('home.countN', { n });
    if (empty) { empty.hidden = n > 0; empty.textContent = current === 'saved' ? t('home.noSaved') : t('home.noMatch'); }
  };
  chips.forEach((c) => c.addEventListener('click', () => { current = c.dataset.chip!; apply(); }));
  document.addEventListener('bo:saved', () => current === 'saved' && apply());
  apply();
}
