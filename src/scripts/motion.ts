// Motion layer for the guest site.
//
// Budget rules (keep it light):
//  - only transform / opacity are animated by the reveal and image fades (compositor friendly);
//  - one requestAnimationFrame per frame for everything that follows the scroll position;
//  - IntersectionObserver for reveals (no scroll listener per element), unobserved after the first reveal;
//  - nothing runs while idle; everything is skipped for prefers-reduced-motion.

export const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
/** Hermite smoothstep: 0 at 0, 1 at 1, zero slope at both ends (no visible start/stop). */
export const smoothstep = (p: number) => { const t = clamp(p); return t * t * (3 - 2 * t); };

/**
 * Scroll-linked state of the header, written as CSS custom properties.
 *   --p  linear progress  p = clamp(scrollY / D)   (D = --hdr-e, the travel of the hanging search pill).
 *        Linear on purpose: while p < 1 the pill moves exactly as fast as the page, so it feels attached to it.
 *   --q  eased progress   q = smoothstep(p)        shape morph (widths, label fade) starts and ends without a jolt.
 *   --s  shadow progress  s = clamp(scrollY / 48)  hairline -> soft shadow.
 * Layout height of the header never changes, so no scroll anchoring feedback loop is possible.
 */
export function initHeaderMotion(hdr: HTMLElement) {
  const home = hdr.classList.contains('hdr--home');
  const wide = matchMedia('(min-width: 768px)');
  let D = 1;
  let ticking = false;
  let lastP = -1;
  let lastS = -1;

  const readD = () => { D = parseFloat(getComputedStyle(hdr).getPropertyValue('--hdr-e')) || 52; };
  const paint = () => {
    ticking = false;
    const y = window.scrollY;
    const s = clamp(y / 48);
    if (Math.abs(s - lastS) > 0.004) { lastS = s; hdr.style.setProperty('--s', s.toFixed(3)); }
    if (!home) return;
    const p = wide.matches ? clamp(y / D) : 1;
    if (Math.abs(p - lastP) < 0.002 && p !== 0 && p !== 1) return;
    lastP = p;
    hdr.style.setProperty('--p', p.toFixed(4));
    hdr.style.setProperty('--q', smoothstep(p).toFixed(4));
    // the icon tabs fade out with --q; once faded they must not catch clicks or focus
    hdr.classList.toggle('is-docked', p > 0.45);
  };
  const request = () => { if (!ticking) { ticking = true; requestAnimationFrame(paint); } };

  readD();
  paint();
  addEventListener('scroll', request, { passive: true });
  addEventListener('resize', () => { readD(); lastP = -1; request(); }, { passive: true });
  wide.addEventListener?.('change', () => { lastP = -1; request(); });
}

/** Stagger rule: 55 ms per step, at most 5 steps, so the last item of a batch never waits more than 275 ms. */
const STEP_MS = 55;
const MAX_STEPS = 5;
const REVEAL = '.hx-spot-media, .hx-spot-text, .hx-numbers, .hx-quote figure, .hx-long > a, .hx-how li, .hx-posts > *, .jr-grid li, .card, .l-block, .rt-card, .pg-head, .ftr-grid, .hero-note, .rq-sum, .panel';

function initReveal() {
  if (!('IntersectionObserver' in window)) return;
  const nodes = Array.from(document.querySelectorAll<HTMLElement>(REVEAL));
  if (!nodes.length) return;
  const vh = innerHeight;
  // Elements already on screen get a short fade (no travel), the rest wait until they are 8% inside the viewport.
  const io = new IntersectionObserver((entries) => {
    const batch = entries.filter((e) => e.isIntersecting).map((e) => e.target as HTMLElement);
    if (!batch.length) return;
    // Reading order: rows top to bottom (8 px buckets), then left to right.
    batch.sort((a, b) => {
      const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
      return Math.round(ra.top / 8) - Math.round(rb.top / 8) || ra.left - rb.left;
    });
    batch.forEach((el, i) => {
      el.style.setProperty('--d', Math.min(i, MAX_STEPS) * STEP_MS + 'ms');
      el.classList.add('is-in');
      io.unobserve(el);
      el.addEventListener('transitionend', () => { el.classList.remove('rv'); el.style.removeProperty('--d'); }, { once: true });
    });
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0.01 });
  nodes.forEach((el) => {
    const top = el.getBoundingClientRect().top;
    el.classList.add('rv');
    if (top < vh * 0.92) el.classList.add('rv-soft');
    io.observe(el);
  });
}

/** Images fade in when they finish loading instead of popping in. */
function initImageFade() {
  document.querySelectorAll<HTMLImageElement>('main img').forEach((img) => {
    if (img.complete) return;
    img.classList.add('img-wait');
    const done = () => img.classList.remove('img-wait');
    img.addEventListener('load', done, { once: true });
    img.addEventListener('error', done, { once: true });
  });
}

export function initMotion() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  initImageFade();
  initReveal();
}
