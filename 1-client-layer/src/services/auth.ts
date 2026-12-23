import { Platform } from 'react-native';

export interface AuthSession {
  user_id: string;
  email: string;
  name: string;
  avatar_url?: string;
  token?: string;
  isGuest: boolean;
}

const SESSION_KEY = 'mathsai_auth_session_v1';
let memorySession: AuthSession | null = null;
let activeBearerToken: string | null = null;

export function getActiveBearerToken(): string | null {
  return activeBearerToken;
}

export function setActiveBearerToken(token: string | null): void {
  activeBearerToken = token;
}

export async function saveSession(session: AuthSession): Promise<void> {
  memorySession = session;
  activeBearerToken = session.token ?? null;
  if (Platform.OS === 'web') {
    try {
      globalThis.localStorage?.setItem(SESSION_KEY, JSON.stringify(session));
    } catch {
      // Ignore storage errors on restricted web contexts
    }
    return;
  }
  try {
    // eslint-disable-next-line @typescript-eslint/no-var-requires
    const SecureStore = require('expo-secure-store') as {
      setItemAsync: (k: string, v: string) => Promise<void>;
    };
    await SecureStore.setItemAsync(SESSION_KEY, JSON.stringify(session));
  } catch {
    // Fall back to in-memory session
  }
}

export async function loadSession(): Promise<AuthSession | null> {
  if (memorySession) {
    activeBearerToken = memorySession.token ?? null;
    return memorySession;
  }
  let raw: string | null = null;
  if (Platform.OS === 'web') {
    try {
      raw = globalThis.localStorage?.getItem(SESSION_KEY) ?? null;
    } catch {
      raw = null;
    }
  } else {
    try {
      // eslint-disable-next-line @typescript-eslint/no-var-requires
      const SecureStore = require('expo-secure-store') as {
        getItemAsync: (k: string) => Promise<string | null>;
      };
      raw = await SecureStore.getItemAsync(SESSION_KEY);
    } catch {
      raw = null;
    }
  }
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as AuthSession;
    memorySession = parsed;
    activeBearerToken = parsed.token ?? null;
    return parsed;
  } catch {
    return null;
  }
}

export async function clearSession(): Promise<void> {
  memorySession = null;
  activeBearerToken = null;
  if (Platform.OS === 'web') {
    try {
      globalThis.localStorage?.removeItem(SESSION_KEY);
    } catch {
      // Ignore
    }
    return;
  }
  try {
    // eslint-disable-next-line @typescript-eslint/no-var-requires
    const SecureStore = require('expo-secure-store') as {
      deleteItemAsync: (k: string) => Promise<void>;
    };
    await SecureStore.deleteItemAsync(SESSION_KEY);
  } catch {
    // Ignore
  }
}

export const GOOGLE_CLIENT_CONFIG = {
  androidClientId: process.env.EXPO_PUBLIC_GOOGLE_ANDROID_CLIENT_ID ?? '',
  iosClientId: process.env.EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID ?? '',
  webClientId: process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID ?? '',
};

export function isGoogleAuthConfigured(): boolean {
  return Boolean(
    GOOGLE_CLIENT_CONFIG.androidClientId ||
      GOOGLE_CLIENT_CONFIG.iosClientId ||
      GOOGLE_CLIENT_CONFIG.webClientId
  );
}
