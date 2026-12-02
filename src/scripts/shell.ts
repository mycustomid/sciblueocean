// Shell behaviour shared by every guest page.
import { $, $$, savedIds } from './core';
import { initPill } from './pill';

function wirePopover(btnSel: string) {
  $$(btnSel).forEach((btn) => {
    const pop = document.getElementById(btn.getAttribute('aria-controls') || '');
    if (!pop) return;
    const close = (focus = false) => { pop.hidden = true; btn.setAttribute('aria-expanded', 'false'); if (focus) btn.focus(); };
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const open = pop.hidden;
      $$('.pop').forEach((p) => { p.hidden = true; });
      $$('[aria-controls][aria-haspopup]').forEach((b) => b.setAttribute('aria-expanded', 'false'));
      pop.hidden = !open;
      btn.setAttribute('aria-expanded', String(open));
      if (open) pop.querySelector<HTMLElement>('a')?.focus();
    });
    document.addEventListener('click', (e) => { if (!pop.hidden && !pop.contains(e.target as Node)) close(); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !pop.hidden) close(true); });
  });
}

export function initShell() {
  wirePopover('[data-menu]');
  wirePopover('[data-lang]');
  const hdr = $<HTMLElement>('.hdr');
  if (hdr) {
    const setH = () => document.documentElement.style.setProperty('--hdr-h', hdr.offsetHeight + 'px');
    setH();
    new ResizeObserver(setH).observe(hdr);
    if (hdr.classList.contains('hdr--home')) {
      const onScroll = () => hdr.classList.toggle('is-scrolled', window.scrollY > 24);
      onScroll();
      addEventListener('scroll', onScroll, { passive: true });
    }
  }
  const paintSaved = () => $$('[data-saved-count]').forEach((el) => { const n = savedIds().length; el.textContent = String(n); el.hidden = n === 0; });
  paintSaved();
  document.addEventListener('bo:saved', paintSaved);
  initPill();
}
