// Where each residence is, as far as it is public. Only the neighbourhood is known today.
// When a precise public address or coordinates exist, fill `lat`/`lng` (preferred by the map) and `address`;
// nothing else in the code needs to change. Never put a guessed value here.
import type { Lang } from './listings';

export interface Location {
  /** Free-text query for the map embed and the "Open in Google Maps" link. */
  query: string;
  /** Subtitle under the "Where you'll be" heading. */
  label: Record<Lang, string>;
  lat?: number;
  lng?: number;
  /** Public street address. While undefined the page says the address is shared after confirmation. */
  address?: string;
  /** Overrides the generated "Open in Google Maps" link (for example a short link to the exact pin). */
  mapsUrl?: string;
}

const BONAPRISO: Location = {
  query: 'Bonapriso, Douala, Cameroun',
  label: { fr: 'Bonapriso, Douala, Cameroun', en: 'Bonapriso, Douala, Cameroon' },
};

export const LOCATIONS: Record<'miague' | 'ebene' | 'amara', Location> = {
  miague: { ...BONAPRISO },
  ebene: { ...BONAPRISO },
  amara: { ...BONAPRISO },
};

const hasPoint = (l: Location) => typeof l.lat === 'number' && typeof l.lng === 'number';

/** Keyless embed URL (no API key, no script). Prefers coordinates over the text query. */
export function mapEmbedUrl(l: Location, lang: Lang) {
  const q = hasPoint(l) ? `${l.lat},${l.lng}` : l.query;
  return `https://www.google.com/maps?q=${encodeURIComponent(q)}&z=15&hl=${lang}&output=embed`;
}

export function mapsLink(l: Location) {
  if (l.mapsUrl) return l.mapsUrl;
  const q = hasPoint(l) ? `${l.lat},${l.lng}` : l.query;
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(q)}`;
}
