import { useEffect, useState } from 'react';
import { createI18n, type Language } from '@bookd/shared-i18n';

const LANGUAGE_KEY = 'bookd.dashboard.language';

export function useDashboardI18n() {
  const [language, setLanguage] = useState<Language>(() => localStorage.getItem(LANGUAGE_KEY) === 'ro' ? 'ro' : 'en');
  const instance = createI18n(language);
  useEffect(() => { localStorage.setItem(LANGUAGE_KEY, language); }, [language]);
  return {
    language,
    setLanguage: (next: Language) => setLanguage(next),
    t: (key: string, fallback?: string) => instance.t(key, { defaultValue: fallback ?? key }),
  };
}

export type { Language };
