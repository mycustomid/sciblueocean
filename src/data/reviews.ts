// Guest reviews keyed by listing id. Intentionally empty: nothing is rendered until real reviews exist.
// The review component (components/Reviews.astro) shows nothing while a listing has no entry here.
export interface Review { author: string; date: string; rating: number; text: { fr?: string; en?: string } }
export const REVIEWS: Record<string, Review[]> = {};
