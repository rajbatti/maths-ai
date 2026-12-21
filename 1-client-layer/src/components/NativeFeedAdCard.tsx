import React, { useState } from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { showRewardedVideo } from '../services/ads';
import { colors, radius, spacing } from '../theme/tokens';

interface NativeFeedAdCardProps {
  headline: string;
  cta: string;
  network?: string;
}

/**
 * Blended Native Feed Ad Card (Section 9.1).
 * Appears strictly between feed cards (every 6-8 cards), never during an active quiz timer.
 */
export function NativeFeedAdCard({ headline, cta, network = 'AdMob / Meta Mediation' }: NativeFeedAdCardProps) {
  const [unlocked, setUnlocked] = useState(false);

  const handlePress = async () => {
    const res = await showRewardedVideo('unlock_2x_daily_drills');
    if (res.completed) setUnlocked(true);
  };

  return (
    <View style={styles.card}>
      <View style={styles.row}>
        <Text style={styles.sponsorTag}>SPONSORED · {network.toUpperCase()}</Text>
        <Ionicons name="sparkles" size={16} color={colors.accent} />
      </View>
      <Text style={styles.headline}>{headline}</Text>
      <Text style={styles.sub}>
        Voluntary rewarded unlock — never interrupts your active countdown timer.
      </Text>
      <TouchableOpacity
        style={[styles.btn, unlocked && styles.btnDone]}
        onPress={handlePress}
        disabled={unlocked}
      >
        <Text style={styles.btnText}>{unlocked ? '2x Drills Unlocked!' : cta}</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: '#131D35',
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: '#334155',
    borderStyle: 'dashed',
    padding: spacing.lg,
    gap: spacing.sm,
  },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  sponsorTag: { color: colors.textMuted, fontSize: 10, fontWeight: '800', letterSpacing: 0.9 },
  headline: { color: colors.text, fontSize: 17, fontWeight: '800' },
  sub: { color: colors.textMuted, fontSize: 13, lineHeight: 19 },
  btn: {
    marginTop: spacing.sm,
    backgroundColor: colors.accent,
    borderRadius: radius.md,
    paddingVertical: 11,
    alignItems: 'center',
  },
  btnDone: { backgroundColor: colors.success },
  btnText: { color: colors.bg, fontWeight: '800', fontSize: 14 },
});
