// Where each residence is, as far as it is public. Miague has an official Google listing; the others only a neighbourhood.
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
  /** Official Google listing: the embed then shows its pin, name and live rating (still keyless). */
  listing?: { id: string; name: string };
}

const BONAPRISO: Location = {
  query: 'Bonapriso, Douala, Cameroun',
  label: { fr: 'Bonapriso, Douala, Cameroun', en: 'Bonapriso, Douala, Cameroon' },
};

export const LOCATIONS: Record<'miague' | 'ebene' | 'amara', Location> = {
  // Listing link supplied by the owner on 2026-12-04.
  miague: {
    ...BONAPRISO,
    lat: 4.0149322,
    lng: 9.7058865,
    address: '2P84+79X, Douala',
    mapsUrl: 'https://maps.app.goo.gl/L5MqQB1DoDzLbaDCA',
    listing: { id: '0x106113002376c975:0x3b1dc40869845871', name: 'Residence Miague by SCI Blue Ocean' },
  },
  ebene: { ...BONAPRISO },
  amara: { ...BONAPRISO },
};

const hasPoint = (l: Location) => typeof l.lat === 'number' && typeof l.lng === 'number';

/** Keyless embed URL (no API key, no script). Prefers coordinates over the text query. */
export function mapEmbedUrl(l: Location, lang: Lang) {
  if (l.listing && hasPoint(l)) {
    const pb = `!1m18!1m12!1m3!1d1500!2d${l.lng}!3d${l.lat}!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s${encodeURIComponent(l.listing.id)}!2s${encodeURIComponent(l.listing.name)}!5e0!3m2!1s${lang}!2scm!4v1700000000000!5m2!1s${lang}!2scm`;
    return `https://www.google.com/maps/embed?pb=${pb}`;
  }
  const q = hasPoint(l) ? `${l.lat},${l.lng}` : l.query;
  return `https://www.google.com/maps?q=${encodeURIComponent(q)}&z=15&hl=${lang}&output=embed`;
}

export function mapsLink(l: Location) {
  if (l.mapsUrl) return l.mapsUrl;
  const q = hasPoint(l) ? `${l.lat},${l.lng}` : l.query;
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(q)}`;
}
