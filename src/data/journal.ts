// Journal articles. Travel facts were checked on 2026-12-04 against the sources listed on each article;
// re-read the source and bump `checked` before changing a rule, a figure or a date.
import { RESIDENCES, type Lang, type Photo } from './listings';

type L = Record<Lang, string>;
const p = (fr: string, en: string): L => ({ fr, en });

export type ArticleBlock =
  | { t: 'p'; v: L }
  | { t: 'h2'; v: L }
  | { t: 'list'; items: L[] }
  | { t: 'facts'; items: { k: L; v: L }[] }
  | { t: 'rain'; caption: L; mm: number[] }
  | { t: 'photos'; items: Photo[] };

export type Topic = 'preparer' | 'sante' | 'reserver' | 'decouvrir';
export const TOPIC_ICON: Record<Topic, string> = { preparer: 'suitcase', sante: 'pulse', reserver: 'shield', decouvrir: 'compass' };

export const TOPICS: { id: Topic; label: L }[] = [
  { id: 'preparer', label: p('Préparer son voyage', 'Plan your trip') },
  { id: 'sante', label: p('Santé', 'Health') },
  { id: 'reserver', label: p('Bien réserver', 'Book smart') },
  { id: 'decouvrir', label: p('Découvrir', 'Discover') },
];

export interface Article {
  slug: string;
  topic: Topic;
  /** Shown under the body (health and money articles). */
  note?: L;
  kicker: L;
  title: L;
  excerpt: L;
  cover: Photo;
  minutes: number;
  checked: string;
  blocks: ArticleBlock[];
  sources: { label: string; href: string }[];
  cta: { label: L; href: string };
}

const miague = (file: string): Photo => {
  const found = RESIDENCES[0].photos.find((x) => x.src.endsWith('/' + file + '.webp'));
  if (!found) throw new Error('Unknown Miague photo: ' + file);
  return found;
};

export const CHECKED = '2026-12-04';

export const ARTICLES: Article[] = [
  {
    slug: 'sejour-a-miague',
    topic: 'reserver',
    kicker: p('La résidence', 'The residence'),
    title: p('Un séjour à Miague, pièce par pièce', 'A stay at Miague, room by room'),
    excerpt: p('Chambre, cuisine, salle d’eau et parking : ce que vous trouvez en ouvrant la porte, en photos.', 'Bedroom, kitchen, bathroom and parking: what you find when you open the door, in photos.'),
    cover: miague('room-1'),
    minutes: 2,
    checked: CHECKED,
    blocks: [
      { t: 'p', v: p('L’appartement en court séjour de la Résidence Miague fait 75 m² : une chambre, un séjour et une cuisine, pour une ou deux personnes. Les photos ci-dessous sont celles de la résidence.', 'The short-stay apartment at Résidence Miague is 75 m²: one bedroom, a living area and a kitchen, for one or two guests. The photos below are of the residence itself.') },
      { t: 'h2', v: p('La chambre', 'The bedroom') },
      { t: 'p', v: p('Un lit double, la climatisation, une télévision et une porte-fenêtre côté balcon.', 'A double bed, air conditioning, a television and a French window on the balcony side.') },
      { t: 'photos', items: [miague('room-4'), miague('room-3')] },
      { t: 'h2', v: p('La cuisine', 'The kitchen') },
      { t: 'p', v: p('Évier, plaque à gaz et réfrigérateur : de quoi préparer vos repas sur place.', 'Sink, gas hob and fridge: enough to cook your own meals.') },
      { t: 'photos', items: [miague('kitchen-1'), miague('kitchen-3')] },
      { t: 'h2', v: p('La salle d’eau', 'The bathroom') },
      { t: 'p', v: p('Une douche vitrée à effet pluie, un lavabo, des serviettes et l’eau chaude.', 'A glass rain shower, a washbasin, towels and hot water.') },
      { t: 'photos', items: [miague('bathroom-3'), miague('bathroom-2')] },
      { t: 'h2', v: p('En arrivant', 'On arrival') },
      { t: 'facts', items: [
        { k: p('Arrivée', 'Check-in'), v: p('À partir de 14 h', 'From 2 PM') },
        { k: p('Départ', 'Check-out'), v: p('12 h, heure du Cameroun', 'Noon, Cameroon time') },
        { k: p('Voiture', 'By car'), v: p('Parking dans la résidence', 'Parking inside the residence') },
        { k: p('Sur place', 'On site'), v: p('Wi-Fi, résidence sécurisée, équipe locale', 'Wi-Fi, secure residence, local team') },
      ] },
      { t: 'photos', items: [miague('parking'), miague('miague-detail')] },
    ],
    sources: [],
    cta: { label: p('Voir les dates à Miague', 'Check dates at Miague'), href: 'stays/miague/' },
  },
  {
    slug: 'arriver-a-douala',
    topic: 'preparer',
    kicker: p('Préparer', 'Before you go'),
    title: p('Arriver à Douala : à régler avant de partir', 'Landing in Douala: sort this out before you fly'),
    excerpt: p('Visa en ligne, passeport, fièvre jaune et déclaration de devises : la liste courte.', 'Online visa, passport, yellow fever and currency declaration: the short list.'),
    cover: miague('miague-hero'),
    minutes: 2,
    checked: CHECKED,
    blocks: [
      { t: 'p', v: p('Les règles ci-dessous sont celles publiées par France Diplomatie pour les ressortissants français (fiche mise à jour le 5 novembre 2026). Avec un autre passeport, confirmez auprès du consulat du Cameroun ou sur le portail officiel.', 'The rules below are those published by France Diplomatie for French nationals (page updated on 5 November 2026). With another passport, confirm with a Cameroonian consulate or on the official portal.') },
      { t: 'h2', v: p('Le visa se demande avant le départ', 'Apply for the visa before you leave') },
      { t: 'p', v: p('La demande se dépose en ligne sur le portail officiel evisacam.cm. Pour un séjour de plus de 30 jours ou pour un motif professionnel, il faut un visa temporaire (jusqu’à 6 mois) ou un visa de long séjour.', 'You apply online on the official portal, evisacam.cm. For stays longer than 30 days or for professional reasons, a temporary visa (up to 6 months) or a long-stay visa is required.') },
      { t: 'h2', v: p('Dans votre bagage à main', 'In your hand luggage') },
      { t: 'list', items: [
        p('Un passeport valable 6 mois après la date de retour prévue', 'A passport valid 6 months beyond your planned return date'),
        p('Un billet retour', 'A return ticket'),
        p('Un justificatif de lieu de séjour', 'Proof of where you will stay'),
        p('La preuve de vaccination contre la fièvre jaune, obligatoire à l’entrée', 'Proof of yellow fever vaccination, mandatory on entry'),
      ] },
      { t: 'p', v: p('Pour le justificatif de séjour, attendez la confirmation de votre réservation : une demande seule n’est pas une confirmation.', 'For proof of accommodation, wait until your booking is confirmed: a request on its own is not a confirmation.') },
      { t: 'h2', v: p('Les devises', 'Cash and currency') },
      { t: 'p', v: p('Au-delà d’un million de francs CFA (environ 1 524 €), les devises et valeurs se déclarent en douane, à l’entrée comme à la sortie.', 'Above one million CFA francs (about €1,524), currency and securities must be declared to customs, both on entry and on exit.') },
      { t: 'h2', v: p('De l’aéroport à Bonapriso', 'From the airport to Bonapriso') },
      { t: 'p', v: p('L’aéroport international de Douala est à environ 7 minutes de Bonapriso, et le centre-ville à environ 15 minutes.', 'Douala International Airport is about 7 minutes from Bonapriso, and the city centre about 15 minutes.') },
    ],
    sources: [
      { label: 'France Diplomatie · Cameroun, entrée / séjour', href: 'https://www.diplomatie.gouv.fr/fr/information-par-pays/cameroun/conseils-aux-voyageurs-entree-sejour' },
      { label: 'evisacam.cm · portail officiel des visas', href: 'https://www.evisacam.cm/' },
    ],
    cta: { label: p('Voir les résidences', 'See the residences'), href: 'stays/' },
  },
  {
    slug: 'saisons-a-douala',
    topic: 'preparer',
    kicker: p('Saisons', 'Seasons'),
    title: p('Quand venir à Douala ? Le calendrier des pluies', 'When to visit Douala: the rain calendar'),
    excerpt: p('Il fait chaud toute l’année. Ce qui change, c’est la pluie : mois par mois.', 'It is warm all year. What changes is the rain: month by month.'),
    cover: miague('miague-side'),
    minutes: 2,
    checked: CHECKED,
    blocks: [
      { t: 'p', v: p('À Douala, les températures moyennes restent autour de 26 à 29 °C toute l’année, avec une forte humidité. Pour choisir vos dates, regardez surtout la pluie.', 'In Douala, average temperatures stay around 26 to 29 °C all year, with high humidity. To pick your dates, look mainly at the rain.') },
      { t: 'rain', caption: p('Pluie moyenne par mois, en millimètres (normales 1991–2020, valeurs arrondies)', 'Average monthly rainfall in millimetres (1991–2020 normals, rounded)'), mm: [36, 66, 130, 211, 216, 343, 432, 592, 503, 295, 145, 28] },
      { t: 'h2', v: p('De décembre à février : le plus sec', 'December to February: the driest') },
      { t: 'p', v: p('Décembre et janvier sont les mois les plus secs. C’est la période la plus simple pour se déplacer.', 'December and January are the driest months, the easiest time to get around.') },
      { t: 'h2', v: p('De juillet à septembre : le plus arrosé', 'July to September: the wettest') },
      { t: 'p', v: p('Août est le mois le plus pluvieux, suivi de septembre et juillet. Prévoyez de la marge sur les trajets et des vêtements qui sèchent vite.', 'August is the rainiest month, followed by September and July. Allow extra time for journeys and pack quick-drying clothes.') },
      { t: 'h2', v: p('Entre les deux', 'In between') },
      { t: 'p', v: p('La pluie monte progressivement de mars à juin, puis redescend en octobre et novembre.', 'Rain builds gradually from March to June, then eases in October and November.') },
    ],
    sources: [
      { label: 'Climate-Zone · Douala, normales 1991–2020', href: 'https://www.climate-zone.com/climate/cm/douala' },
      { label: 'Climates to Travel · Douala', href: 'https://www.climatestotravel.com/climate/cameroon/douala' },
    ],
    cta: { label: p('Choisir mes dates', 'Choose my dates'), href: 'search/' },
  },
  {
    slug: 'prises-argent-paiement',
    topic: 'preparer',
    kicker: p('Pratique', 'Practical'),
    title: p('Prises, francs CFA et paiement du séjour', 'Plugs, CFA francs and paying for your stay'),
    excerpt: p('Le bon adaptateur, la monnaie et la manière de régler votre réservation.', 'The right adapter, the currency and how to pay for your booking.'),
    cover: miague('room-2'),
    minutes: 2,
    checked: CHECKED,
    blocks: [
      { t: 'facts', items: [
        { k: p('Prises', 'Sockets'), v: p('Types C et E', 'Types C and E') },
        { k: p('Courant', 'Power'), v: p('220 V, 50 Hz', '220 V, 50 Hz') },
        { k: p('Monnaie', 'Currency'), v: p('Franc CFA (XAF)', 'CFA franc (XAF)') },
        { k: p('Parité fixe', 'Fixed rate'), v: p('1 € = 655,957 francs CFA', '€1 = 655.957 CFA francs') },
      ] },
      { t: 'h2', v: p('L’électricité', 'Electricity') },
      { t: 'p', v: p('Si le chargeur de votre appareil indique « 100-240 V, 50/60 Hz », un simple adaptateur de prise suffit. Sinon, vérifiez s’il vous faut un convertisseur.', 'If your device’s charger reads “100-240 V, 50/60 Hz”, a plug adapter is enough. Otherwise check whether you need a voltage converter.') },
      { t: 'h2', v: p('Régler votre réservation', 'Paying for your booking') },
      { t: 'p', v: p('Vous ne payez rien au moment de la demande. Une fois la réservation confirmée par notre équipe, vous réglez en ligne via NOKASH : MTN MoMo, Orange Money ou carte bancaire.', 'You pay nothing when you send a request. Once our team confirms the booking, you pay online through NOKASH: MTN MoMo, Orange Money or bank card.') },
    ],
    sources: [
      { label: 'Power Plugs & Sockets · Cameroon', href: 'https://www.power-plugs-sockets.com/cameroon/' },
      { label: 'Wikipedia · Central African CFA franc', href: 'https://en.wikipedia.org/wiki/Central_African_CFA_franc' },
    ],
    cta: { label: p('Lire la FAQ', 'Read the FAQ'), href: 'faq/' },
  },
  {
    slug: 'se-proteger-du-paludisme',
    topic: 'sante',
    kicker: p('Santé', 'Health'),
    title: p('Paludisme : se protéger avant et pendant le séjour', 'Malaria: protect yourself before and during your stay'),
    excerpt: p('Le risque existe dans tout le Cameroun. Traitement préventif, moustiques et fièvre : les réflexes.', 'The risk exists throughout Cameroon. Preventive medicine, mosquitoes and fever: what to do.'),
    cover: miague('room-4'),
    minutes: 3,
    checked: CHECKED,
    blocks: [
      { t: 'p', v: p('Selon les centres américains de prévention des maladies (CDC), la transmission du paludisme concerne l’ensemble du Cameroun. Ils recommandent aux voyageurs un médicament préventif sur ordonnance.', 'According to the US Centers for Disease Control and Prevention (CDC), malaria transmission occurs throughout Cameroon. They recommend that travellers take prescription medicine to prevent it.') },
      { t: 'h2', v: p('Voir un médecin avant de partir', 'See a doctor before you leave') },
      { t: 'p', v: p('Selon le médicament choisi, la prise commence plusieurs jours avant le voyage et continue pendant et après. Prenez rendez-vous assez tôt, et profitez-en pour vérifier vos vaccins, dont la fièvre jaune, obligatoire à l’entrée.', 'Depending on the medicine, you start several days before the trip and continue during and after it. Book the appointment early, and check your vaccinations at the same time, including yellow fever, which is mandatory on entry.') },
      { t: 'h2', v: p('Éviter les piqûres', 'Avoid mosquito bites') },
      { t: 'list', items: [
        p('Porter des manches longues et un pantalon quand c’est possible', 'Wear long sleeves and long trousers when you can'),
        p('Utiliser un répulsif adapté (DEET à 20 % ou plus, icaridine, IR3535 ou huile d’eucalyptus citronné) en suivant la notice', 'Use a suitable repellent (DEET 20% or more, picaridin, IR3535 or oil of lemon eucalyptus) and follow the label'),
        p('Dormir dans une pièce climatisée ou protégée par des moustiquaires aux ouvertures', 'Sleep in an air-conditioned or screened room'),
        p('Utiliser une moustiquaire de lit si le couchage est ouvert sur l’extérieur', 'Use a bed net if where you sleep is open to the outdoors'),
      ] },
      { t: 'h2', v: p('En cas de fièvre', 'If you get a fever') },
      { t: 'p', v: p('Une fièvre pendant le séjour, et jusqu’à un an après le retour, impose de consulter sans attendre. Signalez au médecin que vous revenez d’une zone à paludisme.', 'A fever during your stay, and for up to one year after you return, calls for immediate medical attention. Tell the doctor you have been in a malaria area.') },
    ],
    note: p('Cet article informe et ne remplace pas un avis médical.', 'This article is for information and does not replace medical advice.'),
    sources: [
      { label: 'CDC · Cameroon, Traveler view', href: 'https://wwwnc.cdc.gov/travel/destinations/traveler/none/cameroon' },
      { label: 'France Diplomatie · Cameroun, entrée / séjour', href: 'https://www.diplomatie.gouv.fr/fr/information-par-pays/cameroun/conseils-aux-voyageurs-entree-sejour' },
    ],
    cta: { label: p('Voir les résidences', 'See the residences'), href: 'stays/' },
  },
  {
    slug: 'payer-sans-arnaque',
    topic: 'reserver',
    kicker: p('Sécurité', 'Safety'),
    title: p('Réserver et payer sans se faire arnaquer', 'Book and pay without getting scammed'),
    excerpt: p('Code PIN, pression, validation surprise : les réflexes avant d’envoyer de l’argent pour un logement.', 'PIN codes, pressure, surprise approvals: what to check before sending money for a stay.'),
    cover: miague('room-3'),
    minutes: 2,
    checked: CHECKED,
    blocks: [
      { t: 'h2', v: p('Votre code PIN ne se donne jamais', 'Never share your PIN') },
      { t: 'p', v: p('MTN Cameroon le rappelle : ne communiquez jamais votre code PIN MoMo, même à un agent MTN. Appliquez la même règle à tout compte Mobile Money et à votre carte bancaire.', 'MTN Cameroon says it clearly: never share your MoMo PIN, not even with an MTN agent. Apply the same rule to any Mobile Money account and to your bank card.') },
      { t: 'h2', v: p('Chez nous, l’ordre est le suivant', 'Here, the order is always this') },
      { t: 'facts', items: [
        { k: p('1 · Demande', '1 · Request'), v: p('Rien à payer', 'Nothing to pay') },
        { k: p('2 · Confirmation', '2 · Confirmation'), v: p('L’équipe vérifie la disponibilité', 'The team checks availability') },
        { k: p('3 · Paiement', '3 · Payment'), v: p('En ligne, via NOKASH', 'Online, through NOKASH') },
        { k: p('À garder', 'Keep'), v: p('Votre référence de réservation', 'Your booking reference') },
      ] },
      { t: 'h2', v: p('Quatre réflexes', 'Four habits') },
      { t: 'list', items: [
        p('Vérifier l’adresse du site : sciblueocean.com', 'Check the site address: sciblueocean.com'),
        p('Refuser de payer sous pression, avant toute confirmation', 'Refuse to pay under pressure, before any confirmation'),
        p('Ne jamais valider une opération Mobile Money que vous n’avez pas lancée', 'Never approve a Mobile Money operation you did not start'),
        p('En cas de doute, nous écrire depuis la page Contact avant de payer', 'If in doubt, write to us from the Contact page before paying'),
      ] },
    ],
    sources: [
      { label: 'MTN Cameroon · code PIN MoMo', href: 'https://www.facebook.com/MTNCAMEROON/posts/yello-pour-des-raisons-de-s%C3%A9curit%C3%A9-ne-communiquez-jamais-votre-code-pin-mtn-momo/1857953520905115/' },
    ],
    cta: { label: p('Suivre un paiement', 'Track a payment'), href: 'payment/' },
  },
  {
    slug: 'court-sejour-ou-au-mois',
    topic: 'reserver',
    kicker: p('Comprendre', 'Explained'),
    title: p('À la nuit ou au mois : quel séjour choisir ?', 'By the night or by the month: which stay?'),
    excerpt: p('Deux façons de loger à Bonapriso, et les questions à poser avant de vous engager.', 'Two ways to stay in Bonapriso, and the questions to ask before you commit.'),
    cover: RESIDENCES[1].photos[0],
    minutes: 2,
    checked: CHECKED,
    blocks: [
      { t: 'h2', v: p('À la nuit : la Résidence Miague', 'By the night: Résidence Miague') },
      { t: 'p', v: p('Un appartement d’une chambre de 75 m² pour une ou deux personnes. Le tarif s’affiche selon vos dates, vous envoyez une demande, puis vous payez après confirmation.', 'A 75 m² one-bedroom apartment for one or two guests. The rate appears for your dates, you send a request, then pay after confirmation.') },
      { t: 'h2', v: p('Au mois : Ebène et Amara', 'By the month: Ebène and Amara') },
      { t: 'p', v: p('Deux résidences destinées aux séjours de 1 à 12 mois, présentées pour l’instant en rendus architecturaux. Quand l’équipe n’a pas encore ouvert les réservations, vous pouvez laisser votre intérêt.', 'Two residences designed for stays of 1 to 12 months, shown for now as architectural renders. While the team has not opened bookings, you can register your interest.') },
      { t: 'h2', v: p('Les questions à poser avant de vous engager', 'Questions to ask before committing') },
      { t: 'list', items: [
        p('Quelles sont les dates exactes et la durée ?', 'What are the exact dates and length?'),
        p('Qu’est-ce qui est inclus dans le montant, et qu’est-ce qui est facturé en plus ?', 'What does the amount include, and what is charged on top?'),
        p('Quelles sont les conditions d’annulation et de remboursement ?', 'What are the cancellation and refund terms?'),
        p('Une caution est-elle demandée, et comment est-elle rendue ?', 'Is a deposit required, and how is it returned?'),
        p('Comment et quand payer ?', 'How and when do you pay?'),
      ] },
      { t: 'p', v: p('Faites confirmer les réponses par écrit avant tout règlement.', 'Get the answers confirmed in writing before paying anything.') },
    ],
    sources: [],
    cta: { label: p('Voir les longs séjours', 'See monthly stays'), href: 'monthly/' },
  },
  {
    slug: 'quatre-plats-camerounais',
    topic: 'decouvrir',
    kicker: p('Cuisine', 'Food'),
    title: p('Quatre plats camerounais à connaître', 'Four Cameroonian dishes to know'),
    excerpt: p('Ndolé, eru, mbongo’o tjobi et kondrè : de quoi lire une carte à Douala.', 'Ndolé, eru, mbongo’o tjobi and kondre: how to read a menu in Douala.'),
    cover: miague('kitchen-1'),
    minutes: 2,
    checked: CHECKED,
    blocks: [
      { t: 'h2', v: p('Le ndolé', 'Ndolé') },
      { t: 'p', v: p('Un ragoût relevé à base de feuilles de ndolé (une plante amère), de pâte d’arachide, de viande et de crevettes.', 'A spicy stew of bitterleaf greens and peanut paste, with meat and shrimp.') },
      { t: 'h2', v: p('L’eru', 'Eru') },
      { t: 'p', v: p('Une soupe de feuilles d’eru finement coupées, cuites avec des épinards ou du waterleaf, de l’huile de palme, des écrevisses et du poisson fumé, de la peau de bœuf ou de la viande. Originaire du Sud-Ouest, il se mange généralement avec du fufu de manioc.', 'A soup of finely shredded eru leaves cooked with waterleaf or spinach, palm oil, crayfish and smoked fish, cow skin or beef. Native to the South-West, it is usually eaten with cassava fufu.') },
      { t: 'h2', v: p('Le mbongo’o tjobi', 'Mbongo’o tjobi') },
      { t: 'p', v: p('Une soupe noire et relevée, préparée avec des herbes et des épices locales.', 'A spicy black soup made with native herbs and spices.') },
      { t: 'h2', v: p('Le kondrè', 'Kondre') },
      { t: 'p', v: p('Des plantains non mûrs mijotés avec des herbes et des épices, le plus souvent avec de la viande de chèvre.', 'Unripe plantains stewed with herbs and spices, usually with goat meat.') },
      { t: 'p', v: p('En cas d’allergie à l’arachide ou aux crustacés, demandez la composition avant de commander.', 'If you are allergic to peanuts or shellfish, ask what is in the dish before ordering.') },
    ],
    sources: [{ label: 'Wikipedia · Cameroonian cuisine', href: 'https://en.wikipedia.org/wiki/Cameroonian_cuisine' }],
    cta: { label: p('Un appartement avec cuisine', 'An apartment with a kitchen'), href: 'stays/miague/' },
  },
];

export const articleRoute = (a: Article) => 'journal/' + a.slug + '/';
export const longDate = (iso: string, lang: Lang) =>
  new Intl.DateTimeFormat(lang === 'fr' ? 'fr-FR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(iso + 'T00:00:00Z'));
