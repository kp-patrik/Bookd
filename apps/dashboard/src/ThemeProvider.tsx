import { createContext, useContext, useEffect, useMemo, useState, type PropsWithChildren } from 'react';
import type { ThemeName } from '@bookd/design-tokens';

export type DashboardThemePreference = ThemeName | 'system';
type ThemeContextValue = { preference: DashboardThemePreference; theme: ThemeName; setPreference: (value: DashboardThemePreference) => void };
const ThemeContext = createContext<ThemeContextValue | null>(null);

function systemTheme(): ThemeName {
  return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
}

export function ThemeProvider({ children }: PropsWithChildren) {
  const [preference, setPreferenceState] = useState<DashboardThemePreference>(() => {
    const stored = localStorage.getItem('bookd.dashboard.theme');
    return stored === 'light' || stored === 'dark' || stored === 'system' ? stored : 'system';
  });
  const [system, setSystem] = useState<ThemeName>(systemTheme);
  const theme = preference === 'system' ? system : preference;
  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: light)');
    const update = () => setSystem(media.matches ? 'light' : 'dark');
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme;
    localStorage.setItem('bookd.dashboard.theme', preference);
  }, [preference, theme]);
  const value = useMemo(() => ({ preference, theme, setPreference: setPreferenceState }), [preference, theme]);
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useDashboardTheme() {
  const value = useContext(ThemeContext);
  if (!value) throw new Error('useDashboardTheme must be used within ThemeProvider');
  return value;
}
