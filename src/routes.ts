// Route table for the guest site. Every route exists in French (/experience/<route>) and English (/experience/en/<route>).
export const ROUTES = [
  '', 'search/', 'stays/', 'stays/miague/', 'stays/ebene/', 'stays/amara/',
  'booking/', 'booking/monthly/', 'monthly/', 'manage/', 'payment/', 'contact/', 'app/',
  'faq/', 'policies/', 'our-story/', 'journal/', 'journal/sejour-a-miague/', 'journal/arriver-a-douala/', 'journal/saisons-a-douala/', 'journal/prises-argent-paiement/', 'journal/se-proteger-du-paludisme/', 'journal/payer-sans-arnaque/', 'journal/court-sejour-ou-au-mois/', 'journal/quatre-plats-camerounais/', 'bonapriso/', 'signin/', 'signup/',
] as const;
export type Route = (typeof ROUTES)[number];
