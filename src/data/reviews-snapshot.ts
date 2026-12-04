// Real reviews copied word for word from the residence's public Google listing. Shown only while the live
// service (GET /api/booking/public/google-reviews) is not configured; once the Google key and Place ID are set,
// the live data replaces this. Never add, edit or trim a review here: re-read the listing and update date + count.
import type { Lang } from './listings';

export const REVIEWS_SNAPSHOT: Partial<Record<'miague' | 'ebene' | 'amara', {
  readOn: Record<Lang, string>;
  rating: number;
  count: number;
  maps_url: string;
  reviews: { author: string; rating: number; language: string; text: string }[];
}>> = {
  miague: {
    readOn: { fr: '4 décembre 2026', en: '4 December 2026' },
    rating: 5,
    count: 1,
    maps_url: 'https://maps.app.goo.gl/L5MqQB1DoDzLbaDCA',
    reviews: [
      {
        author: 'Elodie Epee',
        rating: 5,
        language: 'fr',
        text: 'Un véritable équilibre entre chic et modernité ✨ Ce studio meublé offre tout le confort nécessaire pour un séjour agréable, avec toutes les commodités essentielles. Situé dans un quartier résidentiel et paisible, il offre un cadre calme et reposant. Le service est impeccable, l’accueil chaleureux et les prestations à la hauteur. Excellent rapport qualité prix.\nUne adresse que je recommande sans hésiter !',
      },
    ],
  },
};
