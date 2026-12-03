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
  | 'rooftop'
  | 'ac'
  | 'wifi'
  | 'hotwater'
  | 'tv'
  | 'kitchen'
  | 'balcony'
  | 'living';

export const AMENITIES: Record<AmenityId, { icon: string; label: L10n }> = {
  'private-studio': { icon: 'home', label: { fr: 'Appartement privé', en: 'Private apartment' } },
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
  ac: { icon: 'snow', label: { fr: 'Climatisation', en: 'Air conditioning' } },
  wifi: { icon: 'wifi', label: { fr: 'Wi-Fi', en: 'Wi-Fi' } },
  hotwater: { icon: 'drop', label: { fr: 'Eau chaude', en: 'Hot water' } },
  tv: { icon: 'tv', label: { fr: 'Télévision', en: 'Television' } },
  kitchen: { icon: 'utensils', label: { fr: 'Cuisine équipée', en: 'Equipped kitchen' } },
  balcony: { icon: 'door', label: { fr: 'Balcon', en: 'Balcony' } },
  living: { icon: 'home', label: { fr: 'Salon séparé', en: 'Separate living room' } },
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

export interface RoomCategory {
  id: string;
  title: L10n;
  text: L10n;
  size: number; // m2
  /** Not stated for units that are not bookable today. */
  maxGuests?: number;
  bedrooms: number;
  /** How many apartments of this kind the residence has. */
  units: number;
  stay: 'short' | 'long';
  /** Long-stay apartments are occupied for now; only the short-stay one takes requests. */
  occupied: boolean;
  bed?: L10n;
  amenities: AmenityId[];
  photos: Photo[];
}

export interface Residence {
  slug: 'miague' | 'ebene' | 'amara';
  /** Code used by the public API. */
  code: 'MIAGUE' | 'EBENE' | 'AMARA';
  name: string;
  billing: Billing;
  district: L10n;
  /** Number of apartments (Miague: 6 as stated by the owner; planned capacity for the other two). */
  rooms: number;
  photos: Photo[];
  /** True when photos are architectural renders, not photographs. */
  renders: boolean;
  headline: L10n;
  description: L10n[];
  highlights: { icon: string; title: L10n; text: L10n }[];
  roomTypes: RoomType[];
  /** Room categories shown on the listing page (informational; the team assigns the room at confirmation). */
  categories?: RoomCategory[];
}

const A = '/experience/assets/';
const photo = (file: string, width: number, height: number, fr: string, en: string): Photo => ({
  src: A + file,
  width,
  height,
  alt: { fr, en },
});

const room = (file: string, fr: string, en: string) => photo('rooms/' + file + '.webp', 1200, 900, fr, en);
const classicPhotos: Photo[] = [
  room('classic-1', 'Chambre Classic avec lit double', 'Classic room with a double bed'),
  room('classic-2', 'Coin détente de la chambre Classic', 'Seating corner in the Classic room'),
  room('classic-3', 'Salle d’eau de la chambre Classic', 'Bathroom of the Classic room'),
];
const comfortPhotos: Photo[] = [
  room('comfort-1', 'Chambre Confort lumineuse', 'Bright Comfort room'),
  room('comfort-2', 'Séjour de la chambre Confort', 'Living area of the Comfort room'),
  room('comfort-3', 'Coin cuisine de la chambre Confort', 'Kitchenette of the Comfort room'),
];
const suitePhotos: Photo[] = [
  room('suite-1', 'Suite avec salon séparé', 'Suite with a separate living room'),
  room('suite-2', 'Chambre de la Suite', 'Bedroom of the Suite'),
  room('suite-3', 'Salle de bain de la Suite', 'Bathroom of the Suite'),
];

const miaguePhotos: Photo[] = [
  photo('miague-hero.webp', 1024, 1536, 'Façade de la Résidence Miague à Bonapriso', 'Facade of Résidence Miague in Bonapriso'),
  classicPhotos[0],
  comfortPhotos[0],
  suitePhotos[0],
  photo('miague-detail.webp', 1024, 1536, 'Entrée couverte de la résidence', 'Covered entrance of the residence'),
  photo('miague-side.webp', 1024, 1536, 'Façade latérale avec balcons', 'Side facade with balconies'),
  classicPhotos[1], comfortPhotos[1], suitePhotos[1],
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
    rooms: 6,
    photos: miaguePhotos,
    renders: false,
    headline: { fr: 'Votre pied-à-terre à Bonapriso', en: 'Your own place in Bonapriso' },
    description: [
      {
        fr: 'Un appartement d’une chambre de 75 m² pour quelques nuits, avec une adresse facile à retrouver et le soutien d’une équipe locale. Les autres appartements de la résidence sont en long séjour et actuellement occupés.',
        en: 'A 75 m² one-bedroom apartment for a few nights, supported by a local team. The other apartments in this residence are long-stay and currently occupied.',
      },
      {
        fr: 'La Résidence Miague compte 6 appartements à Bonapriso. Une demande n’est pas une confirmation : l’équipe vérifie la disponibilité, puis vous réglez en ligne.',
        en: 'Résidence Miague has 6 apartments in Bonapriso. A request is not a confirmation: the team checks availability, then you pay online.',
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
        title: { fr: 'Appartement 1 chambre à Bonapriso', en: '1-bedroom apartment in Bonapriso' },
        subtitle: { fr: 'Appartement privé · Résidence Miague', en: 'Private apartment · Résidence Miague' },
        maxGuests: 2,
        amenities: ['private-studio', 'ac', 'wifi', 'hotwater', 'tv', 'kitchen', 'secure', 'parking', 'team'],
        photos: [],
      },
    ],
    categories: [
      {
        id: 'one-bed',
        title: { fr: 'Appartement 1 chambre', en: '1-bedroom apartment' },
        text: { fr: 'Le seul appartement en court séjour : une chambre, un séjour et une cuisine, pour une ou deux personnes.', en: 'The only short-stay apartment: one bedroom, a living area and a kitchen, for one or two guests.' },
        size: 75, bedrooms: 1, units: 1, stay: 'short', occupied: false, maxGuests: 2,
        bed: { fr: '1 lit double', en: '1 double bed' },
        amenities: ['ac', 'wifi', 'hotwater', 'tv', 'kitchen'],
        photos: suitePhotos,
      },
      {
        id: 'two-bed',
        title: { fr: 'Appartement 2 chambres', en: '2-bedroom apartment' },
        text: { fr: 'Deux appartements de 2 chambres en long séjour, actuellement occupés.', en: 'Two 2-bedroom apartments for long stays, currently occupied.' },
        size: 100, bedrooms: 2, units: 2, stay: 'long', occupied: true,
        amenities: [],
        photos: comfortPhotos,
      },
      {
        id: 'three-bed',
        title: { fr: 'Appartement 3 chambres', en: '3-bedroom apartment' },
        text: { fr: 'Deux appartements de 3 chambres en long séjour, actuellement occupés.', en: 'Two 3-bedroom apartments for long stays, currently occupied.' },
        size: 150, bedrooms: 3, units: 2, stay: 'long', occupied: true,
        amenities: [],
        photos: [suitePhotos[1], suitePhotos[2]],
      },
      {
        id: 'penthouse',
        title: { fr: 'Penthouse 4 chambres', en: '4-bedroom penthouse' },
        text: { fr: 'Le penthouse de la résidence, en long séjour, actuellement occupé.', en: 'The residence penthouse, for long stays, currently occupied.' },
        size: 250, bedrooms: 4, units: 1, stay: 'long', occupied: true,
        amenities: [],
        photos: [miaguePhotos[5], classicPhotos[1]],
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
      { icon: 'wallet', title: { fr: 'Paiement en ligne', en: 'Online payment' }, text: { fr: 'Après confirmation par l’équipe : MTN MoMo, Orange Money ou carte bancaire.', en: 'After the team confirms: MTN MoMo, Orange Money or bank card.' } },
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
      { icon: 'wallet', title: { fr: 'Paiement en ligne', en: 'Online payment' }, text: { fr: 'Après confirmation par l’équipe : MTN MoMo, Orange Money ou carte bancaire.', en: 'After the team confirms: MTN MoMo, Orange Money or bank card.' } },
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
