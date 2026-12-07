export type Language = 'en' | 'ro';

export const supportedLanguages: readonly Language[] = ['en', 'ro'];

export function isLanguage(value: string): value is Language {
  return supportedLanguages.includes(value as Language);
}
