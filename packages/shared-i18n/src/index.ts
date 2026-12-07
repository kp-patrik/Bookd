import i18next, { type i18n, type InitOptions } from 'i18next';

export type Language = 'en' | 'ro';

export const resources = {
  en: {
    translation: {
      common: {
        appName: 'Bookd',
        back: 'Back',
        save: 'Save',
        cancel: 'Cancel',
        selected: 'Selected',
        choose: 'Choose',
        loading: 'Loading',
        tryAgain: 'Try again',
        error: 'Something went wrong',
        noResults: 'No results yet',
        status: 'Status',
      },
      profile: {
        account: 'Account',
        preferences: 'Preferences',
        personalInformation: 'Personal information',
        paymentMethods: 'Payment methods',
        favorites: 'Favorites',
        notifications: 'Notifications',
        privacy: 'Privacy & data',
        theme: 'Theme',
        language: 'Language',
        languageValue: 'English',
        themeValue: 'System, Dark, or Light',
        legal: 'Terms · Privacy policy · Legal',
      },
      settings: {
        title: 'Make Bookd yours.',
        subtitle: 'Choose a theme that works for you.',
        appearance: 'Appearance',
        dark: 'Dark mode',
        light: 'Light mode',
        system: 'System',
        backHome: 'Back to home',
      },
      dashboard: {
        overview: 'Overview',
        calendar: 'Calendar',
        clients: 'Clients',
        services: 'Services & pricing',
        staff: 'Staff',
        marketing: 'Marketing',
        perks: 'Perks & memberships',
        analytics: 'Analytics',
        reviews: 'Reviews',
        highlights: 'Best this week',
        theme: 'Theme',
        language: 'Language',
        light: 'Light',
        dark: 'Dark',
        system: 'System',
      },
      errors: {
        slot_taken: 'That slot was just taken. Choose another time.',
        hold_expired: 'Your hold expired. Please choose a new time.',
        payment_failed: 'Payment failed. Check your details and try again.',
        offline: 'You are offline. Check your connection and try again.',
        unauthorized: 'Your session expired. Please sign in again.',
      },
    },
  },
  ro: {
    translation: {
      common: {
        appName: 'Bookd',
        back: 'Înapoi',
        save: 'Salvează',
        cancel: 'Anulează',
        selected: 'Selectat',
        choose: 'Alege',
        loading: 'Se încarcă',
        tryAgain: 'Încearcă din nou',
        error: 'Ceva nu a funcționat',
        noResults: 'Niciun rezultat încă',
        status: 'Stare',
      },
      profile: {
        account: 'Cont',
        preferences: 'Preferințe',
        personalInformation: 'Informații personale',
        paymentMethods: 'Metode de plată',
        favorites: 'Favorite',
        notifications: 'Notificări',
        privacy: 'Confidențialitate și date',
        theme: 'Temă',
        language: 'Limbă',
        languageValue: 'Română',
        themeValue: 'Sistem, întunecat sau luminos',
        legal: 'Termeni · Politica de confidențialitate · Legal',
      },
      settings: {
        title: 'Fă Bookd al tău.',
        subtitle: 'Alege tema potrivită pentru tine.',
        appearance: 'Aspect',
        dark: 'Temă întunecată',
        light: 'Temă luminoasă',
        system: 'Sistem',
        backHome: 'Înapoi acasă',
      },
      dashboard: {
        overview: 'Prezentare',
        calendar: 'Calendar',
        clients: 'Clienți',
        services: 'Servicii și prețuri',
        staff: 'Echipă',
        marketing: 'Marketing',
        perks: 'Beneficii și abonamente',
        analytics: 'Analiză',
        reviews: 'Recenzii',
        highlights: 'Cel mai bun din săptămână',
        theme: 'Temă',
        language: 'Limbă',
        light: 'Luminos',
        dark: 'Întunecat',
        system: 'Sistem',
      },
      errors: {
        slot_taken: 'Intervalul tocmai a fost ocupat. Alege altă oră.',
        hold_expired: 'Rezervarea temporară a expirat. Alege o altă oră.',
        payment_failed: 'Plata a eșuat. Verifică datele și încearcă din nou.',
        offline: 'Ești offline. Verifică conexiunea și încearcă din nou.',
        unauthorized: 'Sesiunea a expirat. Autentifică-te din nou.',
      },
    },
  },
} as const;

export function createI18n(language: Language = 'en'): i18n {
  const instance = i18next.createInstance();
  const options: InitOptions = {
    resources,
    lng: language,
    fallbackLng: 'en',
    interpolation: { escapeValue: false },
  };
  void instance.init(options);
  return instance;
}

export function errorMessage(language: Language, code: string): string {
  const instance = createI18n(language);
  return instance.t(`errors.${code}`, { defaultValue: instance.t('common.error') });
}
