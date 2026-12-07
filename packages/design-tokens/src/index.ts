export const colorThemes = {
  dark: {
    bg: '#0B0D12',
    surface1: '#12151C',
    surface2: '#1A1E28',
    surface3: '#232837',
    border: '#262B38',
    textPrimary: '#F3F5F9',
    textSecondary: '#A3ABBD',
    textMuted: '#6B7389',
    primary: '#7C5CFF',
    primarySoft: 'rgba(124, 92, 255, 0.16)',
    perk: '#2DE2A6',
    warning: '#FFB547',
    danger: '#FF5C6C',
    info: '#4DA3FF',
  },
  light: {
    bg: '#F6F7FB',
    surface1: '#FFFFFF',
    surface2: '#F0F1F7',
    surface3: '#E7E9F2',
    border: '#D9DCE8',
    textPrimary: '#171A24',
    textSecondary: '#4C556B',
    textMuted: '#687187',
    primary: '#5B3FE6',
    primarySoft: 'rgba(91, 63, 230, 0.12)',
    perk: '#087F5B',
    warning: '#9A5B00',
    danger: '#B4233C',
    info: '#1264A3',
  },
} as const;

export type ThemeName = keyof typeof colorThemes;
export type ColorTheme = (typeof colorThemes)[ThemeName];

export const designTokens = {
  colors: colorThemes.dark,
  typography: {
    sizes: { xs: 12, sm: 14, md: 16, lg: 18, xl: 22, xxl: 28, display: 34 },
    bodyFont: 'Inter',
    headingFont: 'Plus Jakarta Sans',
    numericFeatureSettings: '"tnum" 1',
  },
  spacing: { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 },
  radius: { input: 12, card: 16, sheet: 24, button: 24 },
  motion: { fast: 180, standard: 240, slow: 280, easing: 'ease-out' },
} as const;

export type DesignTokens = typeof designTokens;
