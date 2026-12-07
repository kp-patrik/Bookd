import { useMemo, useState } from 'react';
import { business, clientProfile, rewards } from './data';

type Language = 'ro' | 'en';

type RewardResult = {
  savings: number;
  message: string;
};

const translations = {
  ro: {
    brand: 'Bookd',
    heroEyebrow: 'Rezerve moderne pentru salonuri și barberi',
    heroTitle: 'Găsește un loc potrivit, rezervă în 30 secunde și câștigă avantaje reale.',
    heroText:
      'Comandă serviciile tale preferate în România, economisește la rezervările anticipate și păstrează programul în control.',
    findSalon: 'Descoperă salonuri',
    businessView: 'Pentru business',
    location: 'București • 15 min de mers',
    trustedBy: '1000+ clienți în ultimele 30 zile',
    rewards: 'Avantaje',
    benefits: 'Avantajele tale',
    checkoutTitle: 'Finalizare rezervare',
    service: 'Serviciu',
    selectDate: 'Alege data',
    total: 'Total',
    deposit: 'Depunere',
    perk: 'Bonus de loialitate',
    bookNow: 'Rezervă acum',
    onTime: 'În program',
    noShow: 'Protecție no-show',
    pointsLabel: 'puncte',
    tier: 'Nivel',
    rewardCount: 'bonusuri active',
    nextReward: 'Următorul bonus',
    policy: 'Politica de anulare',
    businessHeader: 'Panou business',
    occupancy: 'Ocupare',
    availability: 'Disponibilitate',
    emptySlots: 'Sloturi libere',
    depositCapture: 'Depunere capturată',
    rewardEngine: 'Motor de reward-uri',
    rewardDescription: 'Câștigă mai mult când rezervi devreme și revii frecvent.',
    clientSummary: 'Sumar client',
    loyalty: 'Loialitate',
    visits: 'vizite în trimestru',
    saved: 'economisit',
    slotLabel: 'Slot disponibil',
    downTo: 'până la',
    openToday: 'Deschis astăzi'
  },
  en: {
    brand: 'Bookd',
    heroEyebrow: 'Smart booking for salons and barbers',
    heroTitle: 'Find the right studio, book in 30 seconds and unlock rewards that actually matter.',
    heroText:
      'Book your favourite services across Romania, save on early reservations and keep your schedule protected.',
    findSalon: 'Discover salons',
    businessView: 'For businesses',
    location: 'Bucharest • 15 min away',
    trustedBy: '1000+ clients in the last 30 days',
    rewards: 'Rewards',
    benefits: 'Your benefits',
    checkoutTitle: 'Booking summary',
    service: 'Service',
    selectDate: 'Choose date',
    total: 'Total',
    deposit: 'Deposit',
    perk: 'Loyalty perk',
    bookNow: 'Book now',
    onTime: 'On time',
    noShow: 'No-show protection',
    pointsLabel: 'points',
    tier: 'Tier',
    rewardCount: 'active rewards',
    nextReward: 'Next reward',
    policy: 'Cancellation policy',
    businessHeader: 'Business panel',
    occupancy: 'Occupancy',
    availability: 'Availability',
    emptySlots: 'Open slots',
    depositCapture: 'Deposit captured',
    rewardEngine: 'Rewards engine',
    rewardDescription: 'Earn more when you book early and return often.',
    clientSummary: 'Client overview',
    loyalty: 'Loyalty',
    visits: 'visits this quarter',
    saved: 'saved',
    slotLabel: 'Available slot',
    downTo: 'up to',
    openToday: 'Open today'
  }
} as const;

const currencyConfig = {
  code: 'RON',
  locale: 'ro-RO'
};

const formatMoney = (value: number, locale: Language) =>
  new Intl.NumberFormat(locale === 'ro' ? 'ro-RO' : 'en-GB', {
    style: 'currency',
    currency: currencyConfig.code,
    maximumFractionDigits: 0
  }).format(value);

const formatBusinessTime = (iso: string, locale: Language, timeZone: string) =>
  new Intl.DateTimeFormat(locale === 'ro' ? 'ro-RO' : 'en-GB', {
    timeZone,
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit'
  }).format(new Date(iso));

const calculatePerks = (basePrice: number, daysAhead: number, returnVisits: number): RewardResult => {
  const earlyDiscount = daysAhead >= 7 ? basePrice * 0.12 : daysAhead >= 3 ? basePrice * 0.08 : basePrice * 0.05;
  const returnBonus = returnVisits >= 3 ? basePrice * 0.08 : returnVisits >= 2 ? basePrice * 0.04 : 0;
  const loyaltyBonus = basePrice * 0.03;

  const totalSavings = Math.round(earlyDiscount + returnBonus + loyaltyBonus);
  const message = `${formatMoney(totalSavings, 'ro')} ${translations.ro.saved}`;

  return {
    savings: totalSavings,
    message
  };
};

function App() {
  const [language, setLanguage] = useState<Language>('ro');
  const [selectedServiceId, setSelectedServiceId] = useState(business.services[0].id);
  const [selectedSlot, setSelectedSlot] = useState(business.slots[0]);

  const selectedService = useMemo(
    () => business.services.find((service) => service.id === selectedServiceId) ?? business.services[0],
    [selectedServiceId]
  );

  const rewardBreakdown = useMemo(
    () => calculatePerks(selectedService.price, 6, clientProfile.visitsThisQuarter),
    [selectedService.price]
  );

  const depositAmount = Math.round(selectedService.price * 0.3);
  const totalPrice = selectedService.price - rewardBreakdown.savings;
  const t = translations[language];

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand-row">
          <div className="brand-mark">B</div>
          <span>{t.brand}</span>
        </div>

        <div className="header-actions">
          <button type="button" className="button secondary small">
            {t.businessView}
          </button>
          <button type="button" className="language-toggle" onClick={() => setLanguage((current) => (current === 'ro' ? 'en' : 'ro'))}>
            {language === 'ro' ? 'EN' : 'RO'}
          </button>
        </div>
      </header>

      <section className="hero">
        <div className="hero-content">
          <p className="eyebrow">{t.heroEyebrow}</p>
          <h1>{t.heroTitle}</h1>
          <p className="subcopy">{t.heroText}</p>

          <div className="cta-row">
            <button type="button" className="button primary">
              {t.findSalon}
            </button>
            <button type="button" className="button secondary">
              {t.businessView}
            </button>
          </div>

          <div className="meta-row">
            <span>{t.location}</span>
            <span>{t.trustedBy}</span>
          </div>
        </div>

        <div className="floating-card">
          <div className="card-topline">
            <span className="status-pill">{t.openToday}</span>
            <span className="rating">★ 4.9</span>
          </div>

          <div className="mini-business">
            <div>
              <strong>{business.name}</strong>
              <p>{business.city}</p>
            </div>
            <div className="stat-tag">
              {business.reviews} <span>{t.rewardCount}</span>
            </div>
          </div>

          <div className="perk-box">
            <span>{t.rewards}</span>
            <strong>{rewardBreakdown.savings} RON</strong>
            <small>{t.saved}</small>
          </div>
        </div>
      </section>

      <section className="search-panel">
        <div className="field-group">
          <label>{t.location}</label>
          <span>București</span>
        </div>
        <div className="field-group">
          <label>{t.service}</label>
          <span>{selectedService.name}</span>
        </div>
        <div className="field-group">
          <label>{t.selectDate}</label>
          <span>{formatBusinessTime(selectedSlot, language, business.timezone)}</span>
        </div>
      </section>

      <section className="layout-grid">
        <div className="list-panel">
          <div className="section-header">
            <h2>{business.name}</h2>
            <span>{business.rating} ★</span>
          </div>

          <article className="business-card selected">
            <div className="card-header">
              <div>
                <h3>{business.name}</h3>
                <p>{business.address}</p>
              </div>
              <span className="chip">{t.onTime}</span>
            </div>

            <div className="avatars-row">
              <div className="avatar avatar-one">A</div>
              <div className="avatar avatar-two">N</div>
              <div className="avatar avatar-three">M</div>
            </div>

            <div className="service-list">
              {business.services.map((service) => (
                <button
                  key={service.id}
                  type="button"
                  className={`service-item ${service.id === selectedServiceId ? 'active' : ''}`}
                  onClick={() => setSelectedServiceId(service.id)}
                >
                  <div>
                    <strong>{service.name}</strong>
                    <small>{service.duration} min</small>
                  </div>
                  <span>{formatMoney(service.price, language)}</span>
                </button>
              ))}
            </div>
          </article>

          <section className="reward-banner">
            <div>
              <small>{t.rewardEngine}</small>
              <h3>{t.rewardDescription}</h3>
            </div>
            <span className="pill">{rewardBreakdown.savings} RON</span>
          </section>
        </div>

        <aside className="booking-panel">
          <h2>{t.checkoutTitle}</h2>

          <div className="booking-summary">
            <div className="summary-row">
              <span>{t.service}</span>
              <strong>{selectedService.name}</strong>
            </div>
            <div className="summary-row">
              <span>{t.slotLabel}</span>
              <strong>{formatBusinessTime(selectedSlot, language, business.timezone)}</strong>
            </div>
            <div className="summary-row">
              <span>{t.total}</span>
              <strong>{formatMoney(selectedService.price, language)}</strong>
            </div>
            <div className="summary-row accent">
              <span>{t.perk}</span>
              <strong>- {formatMoney(rewardBreakdown.savings, language)}</strong>
            </div>
            <div className="summary-row accent">
              <span>{t.deposit}</span>
              <strong>{formatMoney(depositAmount, language)}</strong>
            </div>
          </div>

          <div className="slot-grid">
            {business.slots.map((slot) => (
              <button
                key={slot}
                type="button"
                className={`slot-item ${slot === selectedSlot ? 'active' : ''}`}
                onClick={() => setSelectedSlot(slot)}
              >
                {formatBusinessTime(slot, language, business.timezone)}
              </button>
            ))}
          </div>

          <div className="final-price-row">
            <div>
              <small>{t.total}</small>
              <strong>{formatMoney(totalPrice, language)}</strong>
            </div>
            <button type="button" className="button primary large">
              {t.bookNow}
            </button>
          </div>

          <div className="promise-box">
            <strong>{t.noShow}</strong>
            <p>{business.noShowRule}</p>
          </div>
        </aside>
      </section>

      <section className="bottom-grid">
        <div className="client-card">
          <div className="section-header compact">
            <h3>{t.clientSummary}</h3>
            <span>{clientProfile.tier}</span>
          </div>

          <div className="profile-row">
            <div className="profile-avatar">A</div>
            <div>
              <strong>{clientProfile.name}</strong>
              <small>{clientProfile.points} {t.pointsLabel}</small>
            </div>
          </div>

          <div className="progress-block">
            <div className="progress-head">
              <span>{t.loyalty}</span>
              <span>{clientProfile.visitsThisQuarter}/4</span>
            </div>
            <div className="progress-bar">
              <span style={{ width: `${(clientProfile.visitsThisQuarter / 4) * 100}%` }} />
            </div>
          </div>

          <div className="reward-list">
            {rewards.map((reward) => (
              <div key={reward.title} className="reward-item">
                <strong>{reward.title}</strong>
                <small>{reward.description}</small>
              </div>
            ))}
          </div>
        </div>

        <div className="business-card dashboard-card">
          <div className="section-header compact">
            <h3>{t.businessHeader}</h3>
            <span>{t.occupancy}</span>
          </div>

          <div className="board-stats">
            <div>
              <strong>72%</strong>
              <small>{t.occupancy}</small>
            </div>
            <div>
              <strong>6</strong>
              <small>{t.emptySlots}</small>
            </div>
            <div>
              <strong>1.4%</strong>
              <small>{t.depositCapture}</small>
            </div>
          </div>

          <div className="mini-calendar">
            <span>Mo</span>
            <span>Tu</span>
            <span>We</span>
            <span>Th</span>
            <span>Fr</span>
            <span>Sa</span>
            <span>Su</span>
            <div className="day filled">9</div>
            <div className="day filled">10</div>
            <div className="day filled">11</div>
            <div className="day open">12</div>
            <div className="day filled">13</div>
            <div className="day open">14</div>
            <div className="day free">15</div>
          </div>

          <div className="promise-box muted">
            <strong>{t.policy}</strong>
            <p>Depunere 30% • anulare cu 12h • credit de 50% pentru întârzieri</p>
          </div>
        </div>
      </section>
    </main>
  );
}

export default App;
