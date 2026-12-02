import type { APIRoute } from 'astro';
import { ROUTES } from '../routes';

const ORIGIN = 'https://sciblueocean.com';
/** Transactional or utility pages: never in the sitemap. */
export const NOT_INDEXED = new Set(['search/', 'booking/', 'booking/monthly/', 'manage/', 'payment/', 'app/', 'signin/', 'signup/']);

export const GET: APIRoute = () => {
  const urls = ROUTES.filter((r) => !NOT_INDEXED.has(r)).flatMap((route) => {
    const fr = `${ORIGIN}/experience/${route}`;
    const en = `${ORIGIN}/experience/en/${route}`;
    const alt = `<xhtml:link rel="alternate" hreflang="fr-CM" href="${fr}"/><xhtml:link rel="alternate" hreflang="en-CM" href="${en}"/><xhtml:link rel="alternate" hreflang="x-default" href="${fr}"/>`;
    return [fr, en].map((loc) => `<url><loc>${loc}</loc>${alt}</url>`);
  });
  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n${urls.join('\n')}\n</urlset>\n`;
  return new Response(xml, { headers: { 'Content-Type': 'application/xml; charset=utf-8' } });
};
