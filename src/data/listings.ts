// Data-driven catalogue of residences and room types for the guest site.
// Only facts that are true today live here. When more room types, sizes, amenities or photos exist,
// they are added through room-types-adapter.ts (API) or by extending this file; no page needs to change.

export type Lang = 'fr' | 'en';
export type L10n = Record<Lang, string>;

export interface Photo {
  src: string;
  width: number;
  height: number;
  alt: L10n;
}

export type AmenityId =
  | 'private-studio'
  | 'secure'
  | 'parking'
  | 'team'
  | 'domotics'
  | 'double-glazing'
  | 'cctv'
  | 'lifts'
  | 'generator'
  | 'borehole'
  | 'gym'
  | 'kids'
  | 'padel'
  | 'rooftop';

export const AMENITIES: Record<AmenityId, { icon: string; label: L10n }> = {
  'private-studio': { icon: 'home', label: { fr: 'Studio privé', en: 'Private studio' } },
  secure: { icon: 'shield', label: { fr: 'Résidence sécurisée', en: 'Secure residence' } },
  parking: { icon: 'car', label: { fr: 'Parking sur place', en: 'On-site parking' } },
  team: { icon: 'users', label: { fr: 'Équipe sur place', en: 'On-site team' } },
  domotics: { icon: 'sparkle', label: { fr: 'Installations domotiques', en: 'Smart home installations' } },
  'double-glazing': { icon: 'window', label: { fr: 'Double vitrage', en: 'Double-glazed windows' } },
  cctv: { icon: 'camera', label: { fr: 'Vidéosurveillance', en: 'CCTV and security systems' } },
  lifts: { icon: 'lift', label: { fr: 'Ascenseurs', en: 'Lifts' } },
  generator: { icon: 'bolt', label: { fr: 'Groupe électrogène', en: 'Generator' } },
  borehole: { icon: 'drop', label: { fr: 'Eau par forage', en: 'Borehole water supply' } },
  gym: { icon: 'dumbbell', label: { fr: 'Salle de sport', en: 'Gym' } },
  kids: { icon: 'smile', label: { fr: 'Espace de jeux pour enfants', en: 'Children’s play area' } },
  padel: { icon: 'ball', label: { fr: 'Terrain de paddle', en: 'Padel court' } },
  rooftop: { icon: 'sun', label: { fr: 'Rooftop aménagé', en: 'Furnished rooftop' } },
};

export type Billing = 'nightly' | 'monthly';

export interface RoomType {
  /** Stable id; also the future key in GET /api/booking/public/room-types. */
  id: string;
  residence: 'miague' | 'ebene' | 'amara';
  billing: Billing;
  title: L10n;
  subtitle: L10n;
  maxGuests: number;
  amenities: AmenityId[];
  /** Photos of this room type. Empty = use the residence photos. */
  photos: Photo[];
}

export interface Residence {
  slug: 'miague' | 'ebene' | 'amara';
  /** Code used by the public API. */
  code: 'MIAGUE' | 'EBENE' | 'AMARA';
  name: string;
  billing: Billing;
  district: L10n;
  /** Number of rooms stated on the existing pages (Miague: 25; planned capacity for the other two). */
  rooms: number;
  photos: Photo[];
  /** True when photos are architectural renders, not photographs. */
  renders: boolean;
  headline: L10n;
  description: L10n[];
  highlights: { icon: string; title: L10n; text: L10n }[];
  roomTypes: RoomType[];
}

const A = '/experience/assets/';
const photo = (file: string, width: number, height: number, fr: string, en: string): Photo => ({
  src: A + file,
  width,
  height,
  alt: { fr, en },
});

const miaguePhotos: Photo[] = [
  photo('miague-hero.webp', 1024, 1536, 'Façade de la Résidence Miague à Bonapriso', 'Facade of Résidence Miague in Bonapriso'),
  photo('miague-detail.webp', 1024, 1536, 'Entrée couverte de la résidence', 'Covered entrance of the residence'),
  photo('miague-side.webp', 1024, 1536, 'Façade latérale avec balcons', 'Side facade with balconies'),
  photo('parking.webp', 1024, 1536, 'Parking au rez-de-chaussée', 'Ground-floor parking'),
  photo('parking-2.webp', 1024, 1536, 'Parking et accès intérieur', 'Parking and inside access'),
];

const ebenePhotos: Photo[] = [
  photo('ebene.webp', 1254, 1254, 'Rendu architectural de la Résidence Ebène', 'Architectural render of Résidence Ebène'),
  photo('ebene-roof.webp', 1339, 1174, 'Rendu du rooftop de la Résidence Ebène', 'Render of the rooftop of Résidence Ebène'),
];

const amaraPhotos: Photo[] = [
  photo('amara.webp', 1012, 1800, 'Rendu architectural de la Résidence Amara', 'Architectural render of Résidence Amara'),
  photo('amara-roof.webp', 1086, 1448, 'Rendu du rooftop de la Résidence Amara', 'Render of the rooftop of Résidence Amara'),
];

const monthlyAmenities: AmenityId[] = [
  'secure', 'domotics', 'double-glazing', 'cctv', 'lifts', 'generator', 'borehole', 'gym', 'kids', 'padel', 'rooftop',
];

const bonapriso: L10n = { fr: 'Bonapriso, Douala', en: 'Bonapriso, Douala' };

export const RESIDENCES: Residence[] = [
  {
    slug: 'miague',
    code: 'MIAGUE',
    name: 'Résidence Miague',
    billing: 'nightly',
    district: bonapriso,
    rooms: 25,
    photos: miaguePhotos,
    renders: false,
    headline: { fr: 'Votre pied-à-terre à Bonapriso', en: 'Your own place in Bonapriso' },
    description: [
      {
        fr: 'Un lieu calme pour quelques nuits, avec une adresse facile à retrouver et le soutien d’une équipe locale. Les autres appartements de la résidence sont actuellement occupés.',
        en: 'A peaceful address for a few nights, supported by a local team. The larger apartments in this residence are currently occupied.',
      },
      {
        fr: 'La Résidence Miague propose 25 chambres à Bonapriso. Une demande n’est pas une confirmation : l’équipe vérifie la disponibilité, puis vous réglez par Mobile Money.',
        en: 'Résidence Miague offers 25 rooms in Bonapriso. A request is not a confirmation: the team checks availability, then you pay by Mobile Money.',
      },
    ],
    highlights: [
      { icon: 'shield', title: { fr: 'Résidence sécurisée', en: 'Secure residence' }, text: { fr: 'Un cadre résidentiel sécurisé à Bonapriso.', en: 'A secure residential setting in Bonapriso.' } },
      { icon: 'car', title: { fr: 'Parking sur place', en: 'On-site parking' }, text: { fr: 'Un parking dans la résidence.', en: 'Parking inside the residence.' } },
      { icon: 'users', title: { fr: 'Équipe sur place', en: 'On-site team' }, text: { fr: 'Une équipe locale vous accompagne pendant votre séjour.', en: 'A local team supports you during your stay.' } },
    ],
    roomTypes: [
      {
        id: 'miague-studio',
        residence: 'miague',
        billing: 'nightly',
        title: { fr: 'Studio à Bonapriso', en: 'Studio in Bonapriso' },
        subtitle: { fr: 'Studio privé · Résidence Miague', en: 'Private studio · Résidence Miague' },
        maxGuests: 2,
        amenities: ['private-studio', 'secure', 'parking', 'team'],
        photos: [],
      },
    ],
  },
  {
    slug: 'ebene',
    code: 'EBENE',
    name: 'Résidence Ebène',
    billing: 'monthly',
    district: bonapriso,
    rooms: 25,
    photos: ebenePhotos,
    renders: true,
    headline: { fr: 'Une nouvelle perspective sur Douala', en: 'A new perspective on Douala' },
    description: [
      {
        fr: 'Résidence de séjours mensuels à Bonapriso, avec un espace rooftop prévu. Les visuels sont des rendus architecturaux, non des photographies d’un logement disponible.',
        en: 'A monthly-stay residence in Bonapriso with a planned rooftop space. Images are architectural renders, not photos of an available apartment.',
      },
      {
        fr: 'Capacité prévue : 25 chambres. Les prestations et la date d’ouverture sont à confirmer avec l’équipe.',
        en: 'Planned capacity: 25 rooms. Amenities and opening date are to be confirmed with the team.',
      },
    ],
    highlights: [
      { icon: 'calendar', title: { fr: 'Séjours au mois', en: 'Monthly stays' }, text: { fr: 'Choisissez une date d’arrivée et une durée de 1 à 12 mois.', en: 'Choose an arrival date and a length of 1 to 12 months.' } },
      { icon: 'sun', title: { fr: 'Rooftop prévu', en: 'Planned rooftop' }, text: { fr: 'Un espace rooftop aménagé est prévu.', en: 'A furnished rooftop space is planned.' } },
      { icon: 'wallet', title: { fr: 'Paiement Mobile Money', en: 'Mobile Money payment' }, text: { fr: 'Après confirmation par l’équipe, par MTN MoMo ou Orange Money.', en: 'After the team confirms, with MTN MoMo or Orange Money.' } },
    ],
    roomTypes: [
      {
        id: 'ebene-monthly',
        residence: 'ebene',
        billing: 'monthly',
        title: { fr: 'Séjour mensuel à Bonapriso', en: 'Monthly stay in Bonapriso' },
        subtitle: { fr: 'Résidence Ebène · rendus architecturaux', en: 'Résidence Ebène · architectural renders' },
        maxGuests: 2,
        amenities: monthlyAmenities,
        photos: [],
      },
    ],
  },
  {
    slug: 'amara',
    code: 'AMARA',
    name: 'Résidence Amara',
    billing: 'monthly',
    district: bonapriso,
    rooms: 25,
    photos: amaraPhotos,
    renders: true,
    headline: { fr: 'Une autre façon de s’installer', en: 'A new way to settle in' },
    description: [
      {
        fr: 'Projet résidentiel à Bonapriso destiné aux séjours mensuels. Les illustrations présentent une intention architecturale.',
        en: 'A residential project in Bonapriso designed for monthly stays. Images show architectural intentions.',
      },
      {
        fr: 'Capacité prévue : 25 chambres. Les prestations et la date d’ouverture sont à confirmer avec l’équipe.',
        en: 'Planned capacity: 25 rooms. Amenities and opening date are to be confirmed with the team.',
      },
    ],
    highlights: [
      { icon: 'calendar', title: { fr: 'Séjours au mois', en: 'Monthly stays' }, text: { fr: 'Choisissez une date d’arrivée et une durée de 1 à 12 mois.', en: 'Choose an arrival date and a length of 1 to 12 months.' } },
      { icon: 'sun', title: { fr: 'Rooftop en rendu', en: 'Rooftop render' }, text: { fr: 'Les rendus montrent un rooftop aménagé.', en: 'The renders show a furnished rooftop.' } },
      { icon: 'wallet', title: { fr: 'Paiement Mobile Money', en: 'Mobile Money payment' }, text: { fr: 'Après confirmation par l’équipe, par MTN MoMo ou Orange Money.', en: 'After the team confirms, with MTN MoMo or Orange Money.' } },
    ],
    roomTypes: [
      {
        id: 'amara-monthly',
        residence: 'amara',
        billing: 'monthly',
        title: { fr: 'Séjour mensuel à Bonapriso', en: 'Monthly stay in Bonapriso' },
        subtitle: { fr: 'Résidence Amara · rendus architecturaux', en: 'Résidence Amara · architectural renders' },
        maxGuests: 2,
        amenities: monthlyAmenities,
        photos: [],
      },
    ],
  },
];

export const residenceBySlug = (slug: string) => RESIDENCES.find((r) => r.slug === slug);

/** Flat list of bookable "listings" (one card each). */
export interface Listing {
  id: string;
  slug: Residence['slug'];
  path: string; // route below /stays/
  residence: Residence;
  type: RoomType;
  photos: Photo[];
}

export function listingsFrom(residences: Residence[] = RESIDENCES): Listing[] {
  return residences.flatMap((residence) =>
    residence.roomTypes.map((type) => ({
      id: type.id,
      slug: residence.slug,
      path: `stays/${residence.slug}/`,
      residence,
      type,
      photos: type.photos.length ? type.photos : residence.photos,
    })),
  );
}
