# Guest site redesign v2 (branch `redesign-v2`)

Goal: the public (guest) side follows the layout and interaction patterns of a modern stay marketplace
(pill search, photo-first cards, split results + map, photo mosaic listing, sticky booking card,
"request to book" page) while keeping Blue Ocean's own identity (logo, ink #173d3f, teal #12373a, gold #b19065).
Nothing from any third-party brand is reused: no logo, name, red, typeface, image or icon.

## Stack
- Astro 5 + Tailwind CSS v4 (already in `package.json`; no new dependency). Pages are rendered from
  `src/pages/experience/[...path].astro` using a route table, one view component per page, FR default and EN under `/en/`.
- Fonts: system sans stack only (no `@fontsource` package is installed, nothing is fetched from third-party hosts).
- Client code: TypeScript modules in `src/scripts/` bundled by Astro. Legacy `public/operations/site.js` is still loaded
  on pages whose behaviour is unchanged (manage, payment, monthly booking, contact, interest form) so the proven API logic stays.

## Route table (FR / EN)
| FR | EN | View | Notes |
|---|---|---|---|
| `/` and `/experience/` | `/experience/en/` | Home | listing grid, pill search, chips. `/` is a copy of the FR home (as before). |
| `/experience/search/` | `/experience/en/search/` | Search | grid + schematic map + filters |
| `/experience/stays/` | `.../stays/` | Stays | all residences (same grid, residence filter chips) |
| `/experience/stays/miague/` | `.../stays/miague/` | Listing | nightly booking card |
| `/experience/stays/ebene/`, `/amara/` | same | Listing | monthly booking card or "coming soon" depending on the public properties API |
| `/experience/booking/` | `.../booking/` | Request to book | Miague nightly request, same endpoint as before |
| `/experience/booking/monthly/` | `.../booking/monthly/` | Monthly request | same markup contract as before, new look |
| `/experience/monthly/` | `.../monthly/` | Monthly living | interest form kept |
| `/experience/manage/`, `/payment/` | same | Restyled | logic unchanged (legacy site.js) |
| `/experience/policies/ faq/ contact/ our-story/ journal/ bonapriso/ signin/ signup/ app/` | same | Restyled | |

All previous URLs still exist. `/experience/signup/` and `/signin/` keep their current "no account needed" content.

## Data
- `src/data/listings.ts`: residences and room types (data driven). Today: one Miague studio type and the two monthly residences.
- `src/data/room-types-adapter.ts`: single place that will read `GET /api/booking/public/room-types` once it exists
  (flag `USE_ROOM_TYPES_API`, off). Until then the static catalogue is used.
- Reviews: component built, renders nothing while the list is empty. No ratings, counters or scarcity text exist.
- Prices: never static. Cards, listing and booking summary show a price only after dates are chosen, from
  `GET /api/booking/public/quote`. The API says `final_total_confirmed: false`, so the wording is
  "final amount confirmed by the team", never "all fees included".

## Not in scope
Staff Studio (`/studio/*`), `php-server`, `operations-server`, `demo-server`, deployment.

## SEO
Indexing stays OFF by default (as today: `noindex` + robots disallow) behind one switch, `PUBLIC_INDEXABLE=1` at build time.
Everything else (JSON-LD, hreflang, canonical, OG, sitemap) is generated either way.

## What is placeholder / data dependent
- Room types: only the Miague studio and one monthly type per monthly residence exist (`src/data/listings.ts`). More types, sizes,
  amenities and photos plug in through `room-types-adapter.ts`; the room-type chooser on the listing page is already in the data model.
- Photos: Miague has exterior, entrance and parking photos only (no studio interior). Ebène and Amara are architectural renders and are labelled as such.
- Reviews: `src/data/reviews.ts` is empty, so no review block, rating or count is rendered.
- Map: schematic street grid (no tiles, no third-party host). Pin positions are not real geography and the caption says so.
- Availability calendar: the API has no per-day availability endpoint, so the calendar picks dates and the quote tells availability.
- Fonts: system sans stack (no font package installed).

## Verification
`npm run build`, then `python tests/redesign_v2_browser.py` (Brave via Playwright, throw-away DB through `tests/serve_local.py`).
Checks: 40 routes without price text before dates, no horizontal scroll at 390px, alt + width/height on all images, canonical/hreflang/JSON-LD,
live quote on cards / listing / map pins, request submission + manage + payment lookup, monthly request, contact and interest forms,
keyboard calendar, focus-trapped dialogs, PWA manifest + service worker. Screenshots: `previews/redesign-v2/`.
`python scripts/package_hostinger.py` still produces the archive with no forbidden files (not uploaded).
