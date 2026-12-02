// Route table for the guest site. Every route exists in French (/experience/<route>) and English (/experience/en/<route>).
export const ROUTES = [
  '', 'search/', 'stays/', 'stays/miague/', 'stays/ebene/', 'stays/amara/',
] as const;
export type Route = (typeof ROUTES)[number];
