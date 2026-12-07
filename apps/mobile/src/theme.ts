import AsyncStorage from '@react-native-async-storage/async-storage';
import { Appearance } from 'react-native';
import { colorThemes, type ColorTheme, type ThemeName } from '@bookd/design-tokens';

const STORAGE_KEY = 'bookd-theme';
export type ThemePreference = ThemeName | 'system';

export async function getStoredTheme(): Promise<ThemePreference | null> {
  const value = await AsyncStorage.getItem(STORAGE_KEY);
  return value === 'dark' || value === 'light' || value === 'system' ? value : null;
}

export async function setStoredTheme(theme: ThemePreference): Promise<void> {
  await AsyncStorage.setItem(STORAGE_KEY, theme);
}

export function getSystemTheme(): ThemeName {
  return Appearance.getColorScheme() === 'light' ? 'light' : 'dark';
}

export function getTheme(name: ThemeName): ColorTheme {
  return colorThemes[name];
}
