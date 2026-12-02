// Route table for the guest site. Every route exists in French (/experience/<route>) and English (/experience/en/<route>).
export const ROUTES = [
  '', 'search/', 'stays/', 'stays/miague/', 'stays/ebene/', 'stays/amara/',
  'booking/', 'booking/monthly/', 'monthly/', 'manage/', 'payment/', 'contact/', 'app/',
  'faq/', 'policies/', 'our-story/', 'journal/', 'bonapriso/', 'signin/', 'signup/',
] as const;
export type Route = (typeof ROUTES)[number];
