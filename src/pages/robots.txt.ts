import type { APIRoute } from 'astro';

/** Indexing is OFF until the owner decides (same as before this redesign). Set PUBLIC_INDEXABLE=1 at build time to open it. */
export const GET: APIRoute = () => {
  const open = import.meta.env.PUBLIC_INDEXABLE === '1';
  const body = open
    ? [
        'User-agent: *',
        'Allow: /experience/',
        'Disallow: /experience/manage/',
        'Disallow: /experience/en/manage/',
        'Disallow: /experience/payment/',
        'Disallow: /experience/en/payment/',
        'Disallow: /experience/booking/',
        'Disallow: /experience/en/booking/',
        'Disallow: /experience/search/',
        'Disallow: /experience/en/search/',
        'Disallow: /studio/',
        'Disallow: /workspace/',
        'Disallow: /api/',
        'Sitemap: https://sciblueocean.com/sitemap.xml',
      ]
    : ['User-agent: *', 'Disallow: /experience/', 'Disallow: /studio/', 'Disallow: /workspace/'];
  return new Response(body.join('\n') + '\n', { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
};
