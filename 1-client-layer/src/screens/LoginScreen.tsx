import React, { useEffect, useState } from 'react';
import { ActivityIndicator, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import * as WebBrowser from 'expo-web-browser';
import * as Google from 'expo-auth-session/providers/google';
import { Ionicons } from '@expo/vector-icons';
import { exchangeGoogleToken } from '../services/api';
import {
  AuthSession,
  GOOGLE_CLIENT_CONFIG,
  isGoogleAuthConfigured,
  saveSession,
} from '../services/auth';
import { colors, radius, shadows, spacing } from '../theme/tokens';

WebBrowser.maybeCompleteAuthSession();

interface LoginScreenProps {
  onSignedIn: (session: AuthSession) => void;
}

function GoogleLoginButton({
  onSignedIn,
  onError,
}: {
  onSignedIn: (session: AuthSession) => void;
  onError: (msg: string) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [request, response, promptAsync] = Google.useAuthRequest({
    androidClientId: GOOGLE_CLIENT_CONFIG.androidClientId || undefined,
    iosClientId: GOOGLE_CLIENT_CONFIG.iosClientId || undefined,
    webClientId: GOOGLE_CLIENT_CONFIG.webClientId || undefined,
  });

  useEffect(() => {
    if (response?.type === 'success') {
      const idToken = response.authentication?.idToken ?? response.params?.id_token;
      const accessToken = response.authentication?.accessToken;
      if (!idToken && !accessToken) {
        onError('Google did not return a valid token.');
        return;
      }
      setBusy(true);
      exchangeGoogleToken({ idToken, accessToken })
        .then(async (session) => {
          await saveSession(session);
          onSignedIn(session);
        })
        .catch(() => onError('Unable to verify Google login with server.'))
        .finally(() => setBusy(false));
    } else if (response?.type === 'error') {
      onError('Google sign-in was cancelled or failed.');
    }
  }, [response, onSignedIn, onError]);

  return (
    <TouchableOpacity
      style={[styles.googleBtn, (!request || busy) && styles.btnDisabled]}
      onPress={() => {
        onError('');
        promptAsync();
      }}
      disabled={!request || busy}
      activeOpacity={0.85}
    >
      {busy ? (
        <ActivityIndicator color={colors.bg} />
      ) : (
        <>
          <Ionicons name="logo-google" size={20} color={colors.bg} />
          <Text style={styles.googleBtnText}>Continue with Google</Text>
        </>
      )}
    </TouchableOpacity>
  );
}

export function LoginScreen({ onSignedIn }: LoginScreenProps) {
  const [error, setError] = useState('');
  const configured = isGoogleAuthConfigured();

  const handleGuest = async () => {
    const guestSession: AuthSession = {
      user_id: 'usr_demo',
      email: 'guest@mathsai.local',
      name: 'Guest Student',
      isGuest: true,
    };
    await saveSession(guestSession);
    onSignedIn(guestSession);
  };

  return (
    <View style={styles.container}>
      <View style={styles.orbTop} />
      <View style={styles.orbBottom} />

      <View style={styles.hero}>
        <View style={styles.logoBadge}>
          <Ionicons name="infinite" size={38} color={colors.bg} />
        </View>
        <Text style={styles.brand}>MathsAI</Text>
        <Text style={styles.tagline}>
          Crack Competitive Math in{' '}
          <Text style={{ color: colors.primary }}>60-Second Reels</Text>
        </Text>
        <Text style={styles.sub}>
          SymPy-verified speed drills, adaptive Elo ratings, and Hinglish + English visual shortcuts.
        </Text>

        <View style={styles.featuresRow}>
          <View style={styles.featurePill}>
            <Ionicons name="flash" size={13} color={colors.accent} />
            <Text style={styles.featureText}>Adaptive Elo</Text>
          </View>
          <View style={styles.featurePill}>
            <Ionicons name="videocam" size={13} color={colors.primary} />
            <Text style={styles.featureText}>Hinglish + EN</Text>
          </View>
          <View style={styles.featurePill}>
            <Ionicons name="shield-checkmark" size={13} color={colors.success} />
            <Text style={styles.featureText}>Verified Math</Text>
          </View>
        </View>
      </View>

      <View style={styles.actions}>
        {configured ? (
          <GoogleLoginButton onSignedIn={onSignedIn} onError={setError} />
        ) : (
          <TouchableOpacity
            style={styles.googleBtn}
            onPress={() =>
              setError(
                'Add EXPO_PUBLIC_GOOGLE_ANDROID_CLIENT_ID / WEB_CLIENT_ID in eas.json to enable live Google Sign-In.'
              )
            }
            activeOpacity={0.85}
          >
            <Ionicons name="logo-google" size={20} color={colors.bg} />
            <Text style={styles.googleBtnText}>Continue with Google</Text>
          </TouchableOpacity>
        )}

        <TouchableOpacity style={styles.guestBtn} onPress={handleGuest} activeOpacity={0.85}>
          <Text style={styles.guestBtnText}>Explore as Guest</Text>
          <Ionicons name="arrow-forward" size={16} color={colors.textSecondary} />
        </TouchableOpacity>

        {error ? <Text style={styles.errorText}>{error}</Text> : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: colors.bg,
    paddingHorizontal: spacing.xl,
    paddingVertical: spacing.xxl,
    justifyContent: 'space-between',
    overflow: 'hidden',
  },
  orbTop: {
    position: 'absolute',
    width: 260,
    height: 260,
    borderRadius: 130,
    backgroundColor: colors.primary,
    opacity: 0.14,
    top: -90,
    right: -70,
  },
  orbBottom: {
    position: 'absolute',
    width: 260,
    height: 260,
    borderRadius: 130,
    backgroundColor: colors.purple,
    opacity: 0.12,
    bottom: -100,
    left: -80,
  },
  hero: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    gap: spacing.md,
  },
  logoBadge: {
    width: 74,
    height: 74,
    borderRadius: 24,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.sm,
    ...shadows.glowCyan,
  },
  brand: {
    color: colors.text,
    fontSize: 34,
    fontWeight: '900',
    letterSpacing: 0.4,
  },
  tagline: {
    color: colors.text,
    fontSize: 22,
    fontWeight: '800',
    textAlign: 'center',
    lineHeight: 30,
  },
  sub: {
    color: colors.textMuted,
    fontSize: 14,
    textAlign: 'center',
    lineHeight: 21,
    maxWidth: 320,
  },
  featuresRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'center',
    gap: 8,
    marginTop: spacing.sm,
  },
  featurePill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    paddingHorizontal: 11,
    paddingVertical: 6,
    borderRadius: radius.pill,
  },
  featureText: { color: colors.textSecondary, fontSize: 11, fontWeight: '700' },
  actions: { gap: spacing.md, paddingBottom: spacing.md },
  googleBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
    backgroundColor: colors.white,
    borderRadius: radius.md,
    paddingVertical: 15,
    ...shadows.card,
  },
  googleBtnText: { color: colors.bg, fontSize: 16, fontWeight: '900' },
  btnDisabled: { opacity: 0.6 },
  guestBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radius.md,
    paddingVertical: 14,
  },
  guestBtnText: { color: colors.textSecondary, fontSize: 14, fontWeight: '800' },
  errorText: {
    color: colors.accent,
    fontSize: 12,
    textAlign: 'center',
    lineHeight: 17,
    fontWeight: '600',
  },
});
