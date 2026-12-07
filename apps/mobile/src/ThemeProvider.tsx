import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import type { PropsWithChildren } from 'react';
import { Appearance } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';
import { colorThemes, type ColorTheme, type ThemeName } from '@bookd/design-tokens';
import { getStoredTheme, getSystemTheme, setStoredTheme, type ThemePreference } from './theme';

type ThemeContextValue = {
  theme: ColorTheme;
  themeName: ThemeName;
  preference: ThemePreference;
  setPreference: (preference: ThemePreference) => void;
  reduceMotion: boolean;
  hydrated: boolean;
};

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({ children }: PropsWithChildren) {
  const [preference, setPreferenceState] = useState<ThemePreference>('dark');
  const [systemTheme, setSystemTheme] = useState<ThemeName>(getSystemTheme());
  const [hydrated, setHydrated] = useState(false);
  const reduceMotion = useReducedMotion() ?? false;

  useEffect(() => {
    let active = true;
    getStoredTheme().then((stored) => {
      if (active) {
        setPreferenceState(stored ?? 'dark');
        setHydrated(true);
      }
    }).catch(() => {
      if (active) setHydrated(true);
    });

    const subscription = Appearance.addChangeListener(({ colorScheme }) => {
      setSystemTheme(colorScheme === 'light' ? 'light' : 'dark');
    });
    return () => {
      active = false;
      subscription.remove();
    };
  }, []);

  const setPreference = (next: ThemePreference) => {
    setPreferenceState(next);
    void setStoredTheme(next);
  };

  const themeName = preference === 'system' ? systemTheme : preference;
  const value = useMemo(() => ({
    theme: colorThemes[themeName],
    themeName,
    preference,
    setPreference,
    reduceMotion,
    hydrated,
  }), [hydrated, preference, reduceMotion, themeName]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeContextValue {
  const value = useContext(ThemeContext);
  if (!value) throw new Error('useTheme must be used within ThemeProvider');
  return value;
}
