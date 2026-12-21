import { Platform } from 'react-native';

export const colors = {
  // Deep OLED-friendly dark canvas
  bg: '#060A13',
  bgAlt: '#090F1D',
  surface: '#0E1626',
  surfaceElevated: '#15213A',
  surfaceGlass: 'rgba(18, 28, 49, 0.88)',
  border: 'rgba(148, 163, 184, 0.14)',
  borderStrong: 'rgba(148, 163, 184, 0.28)',

  // Typography
  text: '#F8FAFC',
  textSecondary: '#CBD5E1',
  textMuted: '#8896AE',

  // High-contrast vibrant accents
  primary: '#22D3EE',
  primarySoft: 'rgba(34, 211, 238, 0.14)',
  primaryGlow: 'rgba(34, 211, 238, 0.28)',

  accent: '#FBBF24',
  accentSoft: 'rgba(251, 191, 36, 0.14)',

  success: '#34D399',
  successSoft: 'rgba(52, 211, 153, 0.15)',

  warning: '#FB923C',
  warningSoft: 'rgba(251, 146, 60, 0.15)',

  danger: '#FB7185',
  dangerSoft: 'rgba(251, 113, 133, 0.15)',

  purple: '#A78BFA',
  purpleSoft: 'rgba(167, 139, 250, 0.15)',

  locked: '#1E293B',
  white: '#FFFFFF',
} as const;

export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 22,
  xxl: 28,
} as const;

export const radius = {
  sm: 10,
  md: 14,
  lg: 20,
  xl: 24,
  pill: 999,
} as const;

export const shadows = {
  card: Platform.select({
    ios: {
      shadowColor: '#000',
      shadowOffset: { width: 0, height: 10 },
      shadowOpacity: 0.35,
      shadowRadius: 18,
    },
    android: { elevation: 8 },
    default: {},
  }),
  glowCyan: Platform.select({
    ios: {
      shadowColor: '#22D3EE',
      shadowOffset: { width: 0, height: 4 },
      shadowOpacity: 0.32,
      shadowRadius: 12,
    },
    android: { elevation: 6 },
    default: {},
  }),
  glowAmber: Platform.select({
    ios: {
      shadowColor: '#FBBF24',
      shadowOffset: { width: 0, height: 4 },
      shadowOpacity: 0.35,
      shadowRadius: 12,
    },
    android: { elevation: 6 },
    default: {},
  }),
};
