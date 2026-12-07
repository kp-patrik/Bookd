import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useState } from 'react';
import { createI18n, resources, type Language } from '@bookd/shared-i18n';

export type { Language };

const STORAGE_KEY = 'bookd.language';
const legacyKeys = {
  bookings: 'bookings',
  upcoming: 'upcoming',
  past: 'past',
  offline: 'offline',
  refresh: 'refresh',
  loading: 'loading',
  empty: 'empty',
  reschedule: 'reschedule',
  directions: 'directions',
  message: 'message',
  cancel: 'cancel',
  rebook: 'rebook',
} as const;

const legacyTranslations = {
  en: { bookings: 'My bookings', upcoming: 'Upcoming', past: 'Past', offline: 'You are offline. Showing your last saved bookings.', refresh: 'Try again', loading: 'Loading bookings', empty: 'No bookings here yet', reschedule: 'Reschedule', directions: 'Directions', message: 'Message', cancel: 'Cancel', rebook: 'Rebook' },
  ro: { bookings: 'Rezervările mele', upcoming: 'Viitoare', past: 'Trecute', offline: 'Ești offline. Îți afișăm ultimele rezervări salvate.', refresh: 'Încearcă din nou', loading: 'Se încarcă rezervările', empty: 'Nu ai încă rezervări aici', reschedule: 'Reprogramează', directions: 'Indicații', message: 'Mesaj', cancel: 'Anulează', rebook: 'Rezervă din nou' },
} as const;

export async function getLanguage(): Promise<Language> {
  return (await AsyncStorage.getItem(STORAGE_KEY)) === 'ro' ? 'ro' : 'en';
}

export async function setLanguage(language: Language): Promise<void> {
  await AsyncStorage.setItem(STORAGE_KEY, language);
}

export function useTranslation() {
  const [language, setLanguageState] = useState<Language>('en');
  const [, refresh] = useState(0);
  useEffect(() => { void getLanguage().then(setLanguageState); }, []);
  const instance = createI18n(language);
  return {
    language,
    t: { ...legacyTranslations[language], common: resources[language].translation.common, profile: resources[language].translation.profile, settings: resources[language].translation.settings },
    translate: (key: string, fallback?: string) => instance.t(key, { defaultValue: fallback ?? key }),
    changeLanguage: async (next: Language) => { await setLanguage(next); setLanguageState(next); refresh((value) => value + 1); },
  };
}
