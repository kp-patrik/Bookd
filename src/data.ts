export type Service = {
  id: string;
  name: string;
  duration: number;
  price: number;
  category: string;
  description: string;
};

export type Business = {
  id: string;
  name: string;
  address: string;
  city: string;
  timezone: string;
  tagline: string;
  rating: number;
  reviews: number;
  responseMinutes: number;
  cover: string;
  services: Service[];
  slots: string[];
  noShowRule: string;
};

export const business: Business = {
  id: 'atelier-nova',
  name: 'Atelier Nova',
  address: 'Bd. Regina Elisabeta 12',
  city: 'București',
  timezone: 'Europe/Bucharest',
  tagline: 'Barber + hair styling premium',
  rating: 4.9,
  reviews: 216,
  responseMinutes: 10,
  cover: 'Salon premium pentru styling și grooming',
  services: [
    {
      id: 'classic-cut',
      name: 'Tuns clasic',
      duration: 45,
      price: 150,
      category: 'Barber',
      description: 'Tuns clasic și finisare cu aparat + styling'
    },
    {
      id: 'beard-care',
      name: 'Îngrijire barbă',
      duration: 30,
      price: 120,
      category: 'Wellness',
      description: 'Tuns, modelare și tratament hidratant'
    },
    {
      id: 'premium-shave',
      name: 'Barbierit premium',
      duration: 60,
      price: 210,
      category: 'Barber',
      description: 'Ras premium, masaj facial și tonic'
    }
  ],
  slots: [
    '2026-10-29T10:00:00Z',
    '2026-10-29T11:30:00Z',
    '2026-10-29T13:00:00Z',
    '2026-10-29T15:30:00Z',
    '2026-10-29T17:00:00Z'
  ],
  noShowRule: 'Depunere de 30% și anulare cu 12h înainte'
};

export const clientProfile = {
  name: 'Andreea',
  tier: 'Gold',
  visitsThisQuarter: 4,
  points: 920,
  nextReward: '150 RON'
};

export const rewards = [
  {
    title: 'Booking anticipat',
    description: 'Rezervă cu 5+ zile înainte și economisești 8%'
  },
  {
    title: 'Return bonus',
    description: 'La a 3-a vizită primești 60 RON cadou'
  },
  {
    title: 'Empty-slot protection',
    description: 'Sloturile neocupate se redistribuie automat pentru a reduce golurile'
  }
];
