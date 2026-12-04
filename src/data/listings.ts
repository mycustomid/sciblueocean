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
  /** Room or area shown; drives the photo tour and the grouped gallery. */
  group?: PhotoGroup;
  /** CSS object-position when a portrait photo is cropped into a landscape frame. */
  focus?: string;
}

export type PhotoGroup = 'room' | 'kitchen' | 'bathroom' | 'exterior' | 'parking';

/** Order of the sections in the photo tour. */
export const PHOTO_GROUPS: { id: PhotoGroup; label: L10n }[] = [
  { id: 'room', label: { fr: 'Chambre', en: 'Bedroom' } },
  { id: 'kitchen', label: { fr: 'Cuisine', en: 'Kitchen' } },
  { id: 'bathroom', label: { fr: 'Salle d’eau', en: 'Bathroom' } },
  { id: 'exterior', label: { fr: 'Extérieur', en: 'Exterior' } },
  { id: 'parking', label: { fr: 'Parking', en: 'Parking' } },
];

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

const shot = (file: string, width: number, height: number, group: PhotoGroup, fr: string, en: string, focus?: string): Photo => ({
  ...photo(file, width, height, fr, en),
  group,
  focus,
});
const inside = (name: string, group: PhotoGroup, fr: string, en: string, focus?: string) =>
  shot('miague/' + name + '.webp', name === 'room-1' ? 1024 : 1200, name === 'room-1' ? 1536 : 1600, group, fr, en, focus);

// Photographs of Résidence Miague supplied by the owner.
const bedroom = {
  bed: inside('room-1', 'room', 'Chambre avec lit double et porte-fenêtre', 'Bedroom with a double bed and French window', '50% 68%'),
  window: inside('room-4', 'room', 'Chambre côté balcon, rideaux et climatisation', 'Bedroom towards the balcony, with curtains and air conditioning', '50% 60%'),
  tv: inside('room-3', 'room', 'Télévision, meuble bas et miroir', 'Television, low cabinet and mirror', '50% 52%'),
  bedside: inside('room-2', 'room', 'Tête de lit en bois et tablette de chevet', 'Wooden headboard and bedside shelf', '50% 55%'),
};
const kitchen = {
  wide: inside('kitchen-1', 'kitchen', 'Cuisine équipée avec plaque à gaz et réfrigérateur', 'Equipped kitchen with gas hob and fridge', '50% 62%'),
  hob: inside('kitchen-3', 'kitchen', 'Évier et plaque à gaz', 'Sink and gas hob', '50% 62%'),
};
const bathroom = {
  basin: inside('bathroom-2', 'bathroom', 'Lavabo, toilettes et serviettes', 'Washbasin, toilet and towels', '50% 45%'),
  shower: inside('bathroom-3', 'bathroom', 'Douche vitrée à effet pluie', 'Glass rain shower', '50% 42%'),
  full: inside('bathroom-1', 'bathroom', 'Salle d’eau avec douche et toilettes', 'Bathroom with shower and toilet', '50% 62%'),
};
const outside = {
  front: shot('miague-hero.webp', 1024, 1536, 'exterior', 'Façade de la Résidence Miague à Bonapriso', 'Facade of Résidence Miague in Bonapriso', '50% 25%'),
  side: shot('miague-side.webp', 1024, 1536, 'exterior', 'Façade latérale avec balcons', 'Side facade with balconies', '50% 35%'),
  entrance: shot('miague-detail.webp', 1024, 1536, 'exterior', 'Entrée couverte de la résidence', 'Covered entrance of the residence', '50% 60%'),
  parking: shot('parking.webp', 1024, 1536, 'parking', 'Parking au rez-de-chaussée', 'Ground-floor parking', '50% 55%'),
  access: shot('parking-2.webp', 1024, 1536, 'parking', 'Parking et accès intérieur', 'Parking and inside access', '50% 50%'),
};

// The first photo is the residence cover and must stay the building. The first five make the cover mosaic
// and the card carousel; the photo tour regroups everything by area.
const miaguePhotos: Photo[] = [
  outside.front, bedroom.bed, kitchen.wide, bathroom.basin, bedroom.window,
  bedroom.tv, bedroom.bedside, kitchen.hob, bathroom.shower, bathroom.full,
  outside.side, outside.entrance, outside.parking, outside.access,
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
        photos: [bedroom.bed, kitchen.wide, bathroom.basin, bedroom.window],
      },
      {
        id: 'two-bed',
        title: { fr: 'Appartement 2 chambres', en: '2-bedroom apartment' },
        text: { fr: 'Deux appartements de 2 chambres en long séjour, actuellement occupés.', en: 'Two 2-bedroom apartments for long stays, currently occupied.' },
        size: 100, bedrooms: 2, units: 2, stay: 'long', occupied: true,
        amenities: [],
        photos: [],
      },
      {
        id: 'three-bed',
        title: { fr: 'Appartement 3 chambres', en: '3-bedroom apartment' },
        text: { fr: 'Deux appartements de 3 chambres en long séjour, actuellement occupés.', en: 'Two 3-bedroom apartments for long stays, currently occupied.' },
        size: 150, bedrooms: 3, units: 2, stay: 'long', occupied: true,
        amenities: [],
        photos: [],
      },
      {
        id: 'penthouse',
        title: { fr: 'Penthouse 4 chambres', en: '4-bedroom penthouse' },
        text: { fr: 'Le penthouse de la résidence, en long séjour, actuellement occupé.', en: 'The residence penthouse, for long stays, currently occupied.' },
        size: 250, bedrooms: 4, units: 1, stay: 'long', occupied: true,
        amenities: [],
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
