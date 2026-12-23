import React, { useState } from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { showRewardedVideo } from '../services/ads';
import { colors, radius, shadows, spacing } from '../theme/tokens';

interface NativeFeedAdCardProps {
  headline: string;
  cta: string;
  network?: string;
  fullScreen?: boolean;
}

export function NativeFeedAdCard({ headline, cta, network = 'AdMob / Meta', fullScreen = false }: NativeFeedAdCardProps) {
  const [unlocked, setUnlocked] = useState(false);

  const handlePress = async () => {
    const res = await showRewardedVideo('unlock_2x_daily_drills');
    if (res.completed) setUnlocked(true);
  };

  return (
    <View style={[styles.card, fullScreen && styles.cardFull]}>
      <View style={styles.orb} />
      <View style={styles.row}>
        <View style={styles.tag}>
          <Ionicons name="sparkles" size={12} color={colors.accent} />
          <Text style={styles.sponsorTag}>POWER-UP · {network.toUpperCase()}</Text>
        </View>
        <Text style={styles.adLabel}>SPONSORED</Text>
      </View>
      <Text style={styles.headline}>{headline}</Text>
      <Text style={styles.sub}>
        Optional rewarded boost — zero interruptions while your quiz countdown runs.
      </Text>
      <TouchableOpacity
        style={[styles.btn, unlocked && styles.btnDone]}
        onPress={handlePress}
        disabled={unlocked}
        activeOpacity={0.85}
      >
        <Ionicons name={unlocked ? 'checkmark-circle' : 'play-circle'} size={18} color={colors.bg} />
        <Text style={styles.btnText}>{unlocked ? '2x Speed Drills Unlocked!' : cta}</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: '#12192B',
    borderRadius: radius.xl,
    borderWidth: 1,
    borderColor: 'rgba(251, 191, 36, 0.32)',
    padding: spacing.lg,
    gap: spacing.sm,
    overflow: 'hidden',
    ...shadows.card,
  },
  cardFull: {
    flex: 1,
    justifyContent: 'center',
    padding: spacing.xl,
  },
  orb: {
    position: 'absolute',
    width: 140,
    height: 140,
    borderRadius: 70,
    backgroundColor: colors.accent,
    opacity: 0.08,
    top: -60,
    right: -40,
  },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  tag: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    backgroundColor: colors.accentSoft,
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: radius.pill,
  },
  sponsorTag: { color: colors.accent, fontSize: 10, fontWeight: '900', letterSpacing: 0.5 },
  adLabel: { color: colors.textMuted, fontSize: 9, fontWeight: '800', letterSpacing: 0.9 },
  headline: { color: colors.text, fontSize: 19, fontWeight: '900', marginTop: 2 },
  sub: { color: colors.textMuted, fontSize: 13, lineHeight: 19 },
  btn: {
    marginTop: spacing.sm,
    flexDirection: 'row',
    gap: 7,
    backgroundColor: colors.accent,
    borderRadius: radius.md,
    paddingVertical: 13,
    alignItems: 'center',
    justifyContent: 'center',
    ...shadows.glowAmber,
  },
  btnDone: { backgroundColor: colors.success },
  btnText: { color: colors.bg, fontWeight: '900', fontSize: 14 },
});
