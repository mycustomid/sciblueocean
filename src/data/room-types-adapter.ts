// Adapter between the room-type catalogue and its source.
//
// Today the catalogue is static (src/data/listings.ts) because the backend has no room-types endpoint.
// When the backend exposes GET /api/booking/public/room-types, switch USE_ROOM_TYPES_API to true and
// complete mapApiRoomType(); every page already consumes the result of loadResidences().
import { RESIDENCES, type Residence, type RoomType, type AmenityId } from './listings';

export const USE_ROOM_TYPES_API = false;
export const ROOM_TYPES_ENDPOINT = '/api/booking/public/room-types';

/** Shape expected from the future endpoint (draft contract, not yet implemented server-side). */
export interface ApiRoomType {
  id: string;
  property: string; // residence slug
  title: { fr: string; en: string };
  subtitle?: { fr: string; en: string };
  max_guests: number;
  amenities: string[];
  photos?: { src: string; width: number; height: number; alt_fr: string; alt_en: string }[];
}

export function mapApiRoomType(row: ApiRoomType, billing: RoomType['billing']): RoomType {
  return {
    id: row.id,
    residence: row.property as RoomType['residence'],
    billing,
    title: row.title,
    subtitle: row.subtitle ?? row.title,
    maxGuests: row.max_guests,
    amenities: row.amenities as AmenityId[],
    photos: (row.photos ?? []).map((p) => ({ src: p.src, width: p.width, height: p.height, alt: { fr: p.alt_fr, en: p.alt_en } })),
  };
}

/** Build-time loader used by every page. */
export async function loadResidences(): Promise<Residence[]> {
  if (!USE_ROOM_TYPES_API) return RESIDENCES;
  // Intentionally not implemented while the endpoint does not exist.
  return RESIDENCES;
}
