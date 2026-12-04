import type { Lang } from './listings';

type L = Record<Lang, string>;
const p = (fr: string, en: string): L => ({ fr, en });

export type Block =
  | { t: 'p'; v: L }
  | { t: 'h2'; v: L }
  | { t: 'faq'; items: { q: L; a: L; icon: string }[] }
  | { t: 'num'; items: { h: L; p: L; icon: string }[] }
  | { t: 'feats'; items: { icon: string; h: L; p: L }[] }
  | { t: 'photos'; files: string[] }
  | { t: 'cards'; items: { h: L; p: L; href: string; n: string }[] }
  | { t: 'links'; items: { label: L; href: string; primary?: boolean; external?: boolean }[] };

export interface InfoPage {
  title: L;
  description: L;
  eyebrow: L;
  h1: L;
  lead?: L;
  blocks: Block[];
  icon: string;
  noindex?: boolean;
}

export const INFO: Record<string, InfoPage> = {
  'faq/': {
    icon: 'info',
    title: p('FAQ · Avant de réserver · SCI Blue Ocean', 'FAQ · Before you book · SCI Blue Ocean'),
    description: p('Réponses aux questions fréquentes : demandes de réservation, séjours mensuels, horaires et paiement en ligne.', 'Answers to common questions: booking requests, monthly stays, check-in times and online payment.'),
    eyebrow: p('GUIDE DU SÉJOUR · FAQ', 'STAY GUIDE · FAQ'),
    h1: p('Avant de réserver, tout savoir.', 'Before you book, know the details.'),
    blocks: [
      {
        t: 'faq',
        items: [
          { icon: 'home', q: p('Quelle résidence puis-je réserver maintenant ?', 'Which residence can I book today?'), a: p('L’appartement 1 chambre (75 m²) de la Résidence Miague reçoit des demandes de réservation. Les cinq autres appartements, en long séjour, sont actuellement occupés.', 'The 1-bedroom apartment (75 m²) at Résidence Miague accepts booking requests. The five other long-stay apartments are currently occupied.') },
          { icon: 'building', q: p('Les séjours mensuels sont-ils ouverts ?', 'Are monthly stays open?'), a: p('Ebène et Amara sont des résidences de séjours mensuels. Quand l’équipe ouvre les réservations d’une résidence, vous choisissez une date d’arrivée et une durée de 1 à 12 mois. Sinon, vous pouvez laisser votre intérêt pour être informé de l’ouverture.', 'Ebène and Amara are monthly-stay residences. When the team opens bookings for a residence, you choose an arrival date and a length of 1 to 12 months. Otherwise you can register your interest to hear when it opens.') },
          { icon: 'tag', q: p('Pourquoi ne vois-je pas de tarif ?', 'Why don’t I see a price?'), a: p('Les tarifs varient selon les dates. Ils s’affichent en direct dès que vous choisissez vos dates ; le montant final est confirmé par l’équipe.', 'Rates change with dates. They appear live as soon as you choose your dates; the final amount is confirmed by the team.') },
          { icon: 'send', q: p('Comment fonctionne une demande ?', 'How does a request work?'), a: p('Choisissez vos dates, consultez le montant indicatif, puis envoyez la demande. L’équipe doit confirmer la disponibilité.', 'Choose your dates, review the indicative amount, then send the request. The team must confirm availability.') },
          { icon: 'clock', q: p('Quels sont les horaires d’arrivée et de départ ?', 'What are check-in and check-out times?'), a: p('L’arrivée commence à 14 h, le départ est prévu à 12 h, heure du Cameroun. Un départ tardif dépend des disponibilités et peut entraîner des frais.', 'Check-in starts at 2 PM and check-out is at noon, Cameroon local time. Late departure depends on availability and may incur a fee.') },
          { icon: 'wallet', q: p('Puis-je payer maintenant ?', 'Can I pay now?'), a: p('Une fois votre réservation confirmée par notre équipe, vous pouvez régler en ligne via NOKASH depuis la page de suivi du paiement : Mobile Money (MTN MoMo ou Orange Money) ou carte bancaire.', 'Once our team confirms your reservation, you can pay online through NOKASH from the payment tracking page: Mobile Money (MTN MoMo or Orange Money) or bank card.') },
        ],
      },
      { t: 'links', items: [{ label: p('Nous contacter', 'Get in touch'), href: 'contact/', primary: true }] },
    ],
  },
  'policies/': {
    icon: 'shield',
    title: p('Conditions et confidentialité · SCI Blue Ocean', 'Policies and privacy · SCI Blue Ocean'),
    description: p('Réservations, tarifs, annulation et vie privée : vos conditions, sans surprise.', 'Reservations, pricing, cancellation and privacy: clear conditions, no surprises.'),
    eyebrow: p('INFORMATION · CONDITIONS', 'INFORMATION · POLICIES'),
    h1: p('Vos conditions, sans surprise.', 'Clear conditions. No surprises.'),
    lead: p('Les présentes informations orientent votre demande. Le contrat définitif et les politiques tarifaires doivent être validés par l’exploitant.', 'This information guides your request. The operator must approve final terms, rates and property policies.'),
    blocks: [
      {
        t: 'num',
        items: [
          { icon: 'calendar', h: p('Réservations', 'Reservations'), p: p('Une demande ne bloque pas un logement. La réservation est confirmée par l’équipe après vérification.', 'A request does not hold a room. Staff confirm each reservation after checking availability.') },
          { icon: 'wallet', h: p('Tarifs et règlements', 'Pricing and payment'), p: p('Les tarifs sont affichés en direct selon vos dates et varient selon les dates et les promotions. Le montant final doit figurer dans la confirmation.', 'Rates are shown live for your dates and vary with dates and promotions. The final amount must be stated in the booking confirmation.') },
          { icon: 'undo', h: p('Annulation et remboursement', 'Cancellation and refunds'), p: p('Les modalités d’annulation et de remboursement seront communiquées avant tout règlement. Aucune politique non vérifiée ne doit être considérée comme contractuelle.', 'Cancellation and refund terms are disclosed before payment. Unverified policy language is not contractual.') },
          { icon: 'lock', h: p('Vie privée', 'Privacy'), p: p('Les coordonnées transmises sont enregistrées pour traiter votre demande. Contactez la résidence pour toute demande d’accès, de correction ou de suppression. Les informations sur le responsable de traitement et la durée de conservation restent à compléter.', 'Contact details are recorded to process your request. Contact the property for access, correction or deletion requests. Data controller and retention information still needs to be completed.') },
        ],
      },
    ],
  },
  'our-story/': {
    icon: 'sparkle',
    title: p('Notre histoire · SCI Blue Ocean', 'Our story · SCI Blue Ocean'),
    description: p('Blue Ocean Collection : des résidences meublées pensées pour le confort, la qualité et le sens de l’accueil, depuis 2022.', 'Blue Ocean Collection: furnished residences designed for comfort, quality and a warm welcome, since 2022.'),
    eyebrow: p('NOTRE HISTOIRE', 'OUR STORY'),
    h1: p('L’art de recevoir, le confort de se sentir chez soi.', 'The art of hospitality, the comfort of feeling at home.'),
    blocks: [
      { t: 'p', v: p('Passionnés par l’immobilier et l’art de l’hospitalité, nous concevons et mettons à disposition des résidences et appartements meublés soigneusement pensés pour répondre aux exigences de confort, de qualité et de service propres à l’hôtellerie.', 'Passionate about property and the art of hospitality, we design and offer furnished residences and apartments carefully conceived to meet the standards of comfort, quality and service associated with the hotel industry.') },
      { t: 'p', v: p('Depuis 2022, nous développons une collection de biens de caractère, alliant élégance, fonctionnalité et prestations de qualité, avec une attention particulière portée au rapport qualité-prix.', 'Since 2022, we have been developing a collection of distinctive properties that combine elegance, functionality and quality amenities, with particular attention to value for money.') },
      { t: 'p', v: p('Nos espaces sont aménagés à partir de matériaux soigneusement sélectionnés, issus aussi bien du savoir-faire local que de fournisseurs internationaux. Chaque détail est étudié pour offrir un cadre de vie agréable, harmonieux et fonctionnel.', 'Our spaces are furnished with carefully selected materials, drawing on both local craftsmanship and international suppliers. Every detail is considered to create a pleasant, harmonious and functional living environment.') },
      { t: 'p', v: p('Au quotidien, nous nous engageons à garantir à nos hôtes un environnement confortable, sécurisé et respectueux des normes d’hygiène, avec un accompagnement attentif à chaque étape de leur séjour, du premier contact jusqu’au départ.', 'Every day, we are committed to providing our guests with a comfortable, secure environment that meets hygiene standards, with attentive support at every stage of their stay, from first contact to departure.') },
      { t: 'p', v: p('Notre ambition : vous offrir bien plus qu’un hébergement, une véritable expérience de séjour où qualité, sérénité et sens de l’accueil se rencontrent.', 'Our ambition: to offer you more than accommodation, a true stay experience where quality, peace of mind and a warm welcome come together.') },
      { t: 'photos', files: ['miague-hero', 'room-1', 'kitchen-1'] },
      { t: 'feats', items: [
        { icon: 'bed', h: p('Meublé avec soin', 'Furnished with care'), p: p('Matériaux sélectionnés, savoir-faire local et fournisseurs internationaux.', 'Selected materials, local craftsmanship and international suppliers.') },
        { icon: 'shield', h: p('Confort et sécurité', 'Comfort and security'), p: p('Un environnement sécurisé et respectueux des normes d’hygiène.', 'A secure environment that meets hygiene standards.') },
        { icon: 'users', h: p('Accompagnement', 'Support'), p: p('Une équipe attentive du premier contact jusqu’au départ.', 'An attentive team from first contact to departure.') },
        { icon: 'tag', h: p('Rapport qualité-prix', 'Value for money'), p: p('Une attention particulière portée au juste prix.', 'Particular attention to a fair price.') },
      ] },
      { t: 'links', items: [{ label: p('Voir les résidences', 'See the residences'), href: 'stays/', primary: true }] },
    ],
  },
  'bonapriso/': {
    icon: 'pin',
    title: p('Bonapriso, un quartier où il fait bon séjourner · SCI Blue Ocean', 'Bonapriso, a neighbourhood where it feels good to stay · SCI Blue Ocean'),
    description: p('Bonapriso, quartier résidentiel de Douala : calme, commerces et services à proximité, aéroport à environ 7 minutes.', 'Bonapriso, a residential neighbourhood of Douala: calm, shops and services nearby, airport about 7 minutes away.'),
    eyebrow: p('BONAPRISO', 'BONAPRISO'),
    h1: p('Bonapriso, un quartier où il fait bon séjourner', 'Bonapriso, a neighbourhood where it feels good to stay'),
    blocks: [
      { t: 'p', v: p('Bonapriso, quartier prisé de la ville de Douala, séduit par son atmosphère résidentielle, son calme et sa sérénité. Il offre un cadre de séjour agréable, tout en permettant de profiter de la proximité des commerces, restaurants, banques et autres commodités. Un équilibre idéal entre tranquillité et vie urbaine.', 'Bonapriso, a sought-after neighbourhood in Douala, is known for its residential atmosphere, calm and tranquillity. It offers a pleasant setting for your stay, with shops, restaurants, banks and other amenities nearby. An ideal balance between peace and urban life.') },
      { t: 'h2', v: p('Votre quartier en pratique', 'Your neighbourhood in practice') },
      { t: 'p', v: p('Idéalement situé, Bonapriso vous permet de rejoindre l’aéroport international de Douala en seulement 7 minutes et le centre-ville en environ 15 minutes.', 'Ideally located, Bonapriso allows you to reach Douala International Airport in just 7 minutes and the city centre in approximately 15 minutes.') },
      { t: 'p', v: p('Vous profitez également d’un accès facile à de nombreux commerces, banques, restaurants, supermarchés et services essentiels pour faciliter votre quotidien.', 'You also have easy access to shops, banks, restaurants, supermarkets and essential services to make everyday life easier.') },
      { t: 'feats', items: [
        { icon: 'plane', h: p('Aéroport : 7 minutes', 'Airport: 7 minutes'), p: p('Aéroport international de Douala.', 'Douala International Airport.') },
        { icon: 'building', h: p('Centre-ville : 15 minutes', 'City centre: 15 minutes'), p: p('Environ, depuis Bonapriso.', 'Approximately, from Bonapriso.') },
        { icon: 'bag', h: p('Commerces', 'Shopping'), p: p('Commerces et supermarchés faciles d’accès.', 'Shops and supermarkets within easy reach.') },
        { icon: 'bank', h: p('Services', 'Services'), p: p('Banques et services essentiels.', 'Banks and essential services.') },
        { icon: 'utensils', h: p('Restaurants', 'Restaurants'), p: p('Des tables à proximité.', 'Places to eat nearby.') },
        { icon: 'tree', h: p('Calme', 'Calm'), p: p('Une atmosphère résidentielle et sereine.', 'A quiet residential atmosphere.') },
      ] },
      { t: 'links', items: [{ label: p('Voir les résidences', 'See the residences'), href: 'stays/', primary: true }, { label: p('Google Maps ↗', 'Google Maps ↗'), href: 'https://www.google.com/maps/search/?api=1&query=Bonapriso+Douala+Cameroon', external: true }] },
    ],
  },
  'signin/': {
    icon: 'user',
    title: p('Votre séjour, sans créer de compte · SCI Blue Ocean', 'Your stay, without an account · SCI Blue Ocean'),
    description: p('Aucun compte client : envoyez une demande avec votre nom et votre e-mail, puis suivez-la avec sa référence.', 'No guest account: send a request with your name and email, then track it with its reference.'),
    eyebrow: p('BLUE OCEAN COLLECTION', 'BLUE OCEAN COLLECTION'),
    h1: p('Votre séjour, sans créer de compte.', 'Your stay, without an account.'),
    lead: p('Envoyez une demande avec votre nom et votre e-mail. Retrouvez-la avec votre référence et le même e-mail. L’accès personnel est réservé à l’équipe de la résidence.', 'Send a stay request with your name and email. Track it using the booking reference and the same email address. Staff access is reserved for the property team.'),
    noindex: true,
    blocks: [
      { t: 'links', items: [{ label: p('Faire une demande', 'Request a stay'), href: 'search/', primary: true }, { label: p('Suivre ma demande', 'Track a request'), href: 'manage/' }] },
      { t: 'p', v: p('Une demande est confirmée uniquement après vérification par la résidence.', 'A request is confirmed only after the property team checks availability.') },
    ],
  },
};
INFO['signup/'] = { ...INFO['signin/'] };
