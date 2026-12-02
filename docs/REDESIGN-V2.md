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
- Reviews: Google reviews only, loaded at run time from the API (see "Google reviews" below). Nothing is rendered, no rating, no counter, until the API returns real data. No scarcity text exists.
- `src/data/locations.ts`: per residence `{ query, label, lat?, lng?, address?, mapsUrl? }`. Today only the neighbourhood is known.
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
- Reviews: hidden until `GET /api/booking/public/google-reviews` answers `configured:true` (needs the owner's Google key and Place IDs).
- Listing map: real Google map (keyless embed iframe), see "Location". Search page map: still the schematic street grid (no tiles, no third-party host); its pins are not real geography and the caption says so. Putting pins on a real map needs real coordinates per residence, which do not exist yet.
- Availability calendar: the API has no per-day availability endpoint, so the calendar picks dates and the quote tells availability.
- Fonts: system sans stack (no font package installed).

## Listing page layout (v2.1)
- The listing uses `.wrap-listing` (max 1360px). Grid at 1024px and up: content column + booking card (330px at 1024, 380px at 1180, 400px at 1360) with a 40-72px gap, so the content column is at least about 560px wide. The sticky card sits under the section nav (`top: header + 76px`) and is limited to the viewport height; it stays in its own column and stops at the end of the grid, above the footer.
- Calendar (`src/scripts/calendar.ts`): the number of months follows the width of its container (a `ResizeObserver`): two months when each has at least 252px (7 columns of 36px) plus a 32px gap, otherwise one month with previous/next arrows. Columns are `1fr`, selected days are drawn with radial gradients so they stay round at any width. Title above it: "Select check-in date", then "N nights in Douala" with the date range; "Clear dates" below. Keyboard navigation is unchanged.
- Section nav under the gallery (Photos, Amenities, Reviews, Location), sticky below the header from 768px up (hidden on phones, where the bottom bar already carries the action). Reviews appears only when there is data; the rating shows in the bar once it is stuck.

## Location
`LOCATIONS[slug]` in `src/data/locations.ts` feeds the section: heading, locality subtitle, a 480px tall (320px on phones) rounded map, two short sentences, "Show more" (native `<details>`), "Open in Google Maps".
- The map is `https://www.google.com/maps?q=<lat,lng if present, else query>&z=15&hl=<lang>&output=embed` in an iframe (`loading=lazy`, `referrerpolicy=no-referrer-when-downgrade`, sandboxed). No API key, no script. The iframe `src` is set by an `IntersectionObserver` only when the visitor scrolls within 300px of it, so the page makes no Google request before that.
- The precise address line ("shared once the booking is confirmed") shows while `address` is undefined. Filling `lat`/`lng` and `address` in `locations.ts` is the only change needed when a public address exists.

## Google reviews
Data flow: browser -> `GET /api/booking/public/google-reviews?property=miague|ebene|amara` (PHP, `php-server/api_app/google_reviews.php`) -> cache file -> (only when stale) `GET https://places.googleapis.com/v1/places/{PLACE_ID}` with `X-Goog-Api-Key` and `X-Goog-FieldMask: rating,userRatingCount,reviews,googleMapsUri`.
- Response: `{configured, rating, count, maps_url, reviews:[{author, author_url, rating, text, relative_time, language}], attribution}`. Without key or Place ID: `{"configured":false}` with HTTP 200 and the page hides the block, the rating lines and the nav entry. Google returns at most 5 reviews (sorted by relevance), so the UI says "a selection ... chosen by Google" and never claims all reviews; the total comes from `userRatingCount`. Reviews keep their own language (`originalText`) and are shown with the author name linked to the Google profile when given. Reviews without text are dropped.
- Cache: one JSON file per residence in `sbo-private/cache/` (outside the web root), 24h. A refresh happens under a file lock, so concurrent visitors cause one Google call. When Google fails: the stale copy is served and Google is not asked again for 5 minutes; with no copy at all the route answers 503 `Reviews unavailable` (the page hides the block). Per-IP limit: 30 requests per 5 minutes on top of the 120/min public-read limit.
- Config keys, only in `sbo-private/config.php` on the server (never in the repo or the front-end): `GOOGLE_PLACES_API_KEY`, `GOOGLE_PLACE_ID_MIAGUE`, `GOOGLE_PLACE_ID_EBENE`, `GOOGLE_PLACE_ID_AMARA`. Optional: `GOOGLE_REVIEWS_TTL` (seconds, default 86400), `GOOGLE_REVIEWS_RETRY` (default 300), `GOOGLE_REVIEWS_CACHE_DIR`, `GOOGLE_PLACES_BASE_URL` (tests only; plain HTTP is accepted only when this is set).
- Local preview: `tests/serve_local.py` stubs the route (`{configured:false}`); with `--sample-reviews` it returns four clearly marked SAMPLE reviews plus `"sample": true`, which makes the page show the "Sample layout: real Google reviews will appear here" ribbon. Only that stub sets `sample`; the PHP route cannot, and the build contains no sample text.
- Tests: `python -m unittest tests.test_google_reviews_php` (fake Google endpoint: missing keys, success, cache hit, stale-on-error, 503, validation, rate limit).
- Google policy (checked 2026-12): Places content other than Place IDs may not be cached or stored unless an agreement allows it, and Google attribution (logo or "Google Maps" text) must be shown next to the data. The 24h cache is the owner's requirement; set `GOOGLE_REVIEWS_TTL` to 0 to stop caching (then every page view costs a Places call). Confirm the terms before turning it on in production.

## Verification
`npm run build`, then `python tests/redesign_v2_browser.py` (Brave via Playwright, throw-away DB through `tests/serve_local.py`).
Checks: 40 routes without price text before dates, no horizontal scroll at 390px, alt + width/height on all images, canonical/hreflang/JSON-LD,
live quote on cards / listing / map pins, request submission + manage + payment lookup, monthly request, contact and interest forms,
keyboard calendar, calendar vs sticky card at 1024/1280/1440/1920, location map (lazy iframe, 480px), reviews (hidden without data, visible with the sample stub on a second server, port 8813), sticky section nav, focus-trapped dialogs, PWA manifest + service worker. Screenshots: `previews/redesign-v2/`.
`python scripts/package_hostinger.py` still produces the archive with no forbidden files (not uploaded).
