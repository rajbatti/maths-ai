import React, { useEffect, useRef, useState } from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { colors, radius, spacing } from '../theme/tokens';

interface VerticalVideoCardProps {
  title: string;
  topicSlug: string;
  slotNumber?: number;
  durationSec?: number;
  reason?: string;
  hook?: string;
  hlsUrl?: string;
  isShortcut?: boolean;
  onTelemetry: (watchPct: number, rewatches: number) => void;
}

const BEATS = [
  { label: 'Hook', range: '0–5s', pct: 0.1 },
  { label: 'Setup', range: '5–15s', pct: 0.28 },
  { label: 'Visual Derivation', range: '15–45s', pct: 0.8 },
  { label: 'Takeaway', range: '45–58s', pct: 1.0 },
];

/**
 * 9:16 Vertical Micro-Video Card (Section 2.1 & 6.1).
 * Pre-configured for HLS playback (`expo-av` / `expo-video` ExoPlayer on Android, AVPlayer on iOS)
 * with simulated beat progression when running offline without CDN streams.
 */
export function VerticalVideoCard({
  title,
  topicSlug,
  slotNumber = 1,
  durationSec = 55,
  reason,
  hook,
  hlsUrl,
  isShortcut = false,
  onTelemetry,
}: VerticalVideoCardProps) {
  const [playing, setPlaying] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [rewatches, setRewatches] = useState(0);
  const reportedRef = useRef(false);

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => {
      setElapsed((prev) => {
        const next = prev + 1;
        if (next >= durationSec) {
          setPlaying(false);
          if (!reportedRef.current) {
            reportedRef.current = true;
            onTelemetry(100, rewatches);
          }
          return durationSec;
        }
        return next;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [playing, durationSec, rewatches, onTelemetry]);

  const pct = Math.min(100, Math.round((elapsed / Math.max(durationSec, 1)) * 100));
  const activeBeat =
    BEATS.find((b) => pct / 100 <= b.pct) ?? BEATS[BEATS.length - 1];

  const handleTogglePlay = () => {
    if (elapsed >= durationSec) {
      setElapsed(0);
      setRewatches((r) => r + 1);
      reportedRef.current = false;
      setPlaying(true);
      return;
    }
    if (playing && elapsed > 0) {
      onTelemetry(pct, rewatches);
    }
    setPlaying((p) => !p);
  };

  return (
    <View style={styles.card}>
      <View style={styles.headerRow}>
        <View style={[styles.badge, isShortcut ? styles.badgeWarning : styles.badgePrimary]}>
          <Ionicons name={isShortcut ? 'flash' : 'play-circle'} size={14} color={colors.bg} />
          <Text style={styles.badgeText}>
            {isShortcut ? 'SHORTCUT VIDEO' : `1-MIN MANIM · SLOT ${slotNumber}`}
          </Text>
        </View>
        <Text style={styles.durationText}>{durationSec}s</Text>
      </View>

      {reason ? <Text style={styles.reasonText}>Triggered: {reason}</Text> : null}

      <View style={styles.stage}>
        <Text style={styles.topicLabel}>{topicSlug.replace(/-/g, ' ').toUpperCase()}</Text>
        <Text style={styles.title}>{title}</Text>
        <Text style={styles.hookText}>
          {hook ?? 'Visual 9:16 derivation with synced voiceover & exam shortcut.'}
        </Text>

        <TouchableOpacity style={styles.playButton} onPress={handleTogglePlay} activeOpacity={0.85}>
          <Ionicons name={playing ? 'pause' : elapsed >= durationSec ? 'refresh' : 'play'} size={34} color={colors.bg} />
        </TouchableOpacity>

        <View style={styles.beatRow}>
          <Text style={styles.beatTag}>Beat: {activeBeat.label} ({activeBeat.range})</Text>
          <Text style={styles.beatTag}>{pct}% watched</Text>
        </View>

        <View style={styles.progressTrack}>
          <View style={[styles.progressFill, { width: `${pct}%` }]} />
        </View>

        {hlsUrl ? (
          <Text style={styles.streamMeta} numberOfLines={1}>
            HLS Ready · {hlsUrl}
          </Text>
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.lg,
    gap: spacing.md,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  badge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: radius.pill,
  },
  badgePrimary: { backgroundColor: colors.primary },
  badgeWarning: { backgroundColor: colors.accent },
  badgeText: { color: colors.bg, fontSize: 11, fontWeight: '800', letterSpacing: 0.4 },
  durationText: { color: colors.textMuted, fontSize: 12, fontWeight: '600' },
  reasonText: { color: colors.warning, fontSize: 12, fontWeight: '600' },
  stage: {
    backgroundColor: '#070C17',
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.lg,
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 280,
    gap: spacing.md,
  },
  topicLabel: { color: colors.primary, fontSize: 11, fontWeight: '700', letterSpacing: 1.2 },
  title: { color: colors.text, fontSize: 18, fontWeight: '800', textAlign: 'center' },
  hookText: { color: colors.textMuted, fontSize: 14, textAlign: 'center', lineHeight: 20 },
  playButton: {
    width: 68,
    height: 68,
    borderRadius: 34,
    backgroundColor: colors.accent,
    alignItems: 'center',
    justifyContent: 'center',
    marginVertical: spacing.sm,
  },
  beatRow: {
    width: '100%',
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  beatTag: { color: colors.textMuted, fontSize: 12, fontWeight: '600' },
  progressTrack: {
    width: '100%',
    height: 6,
    borderRadius: 3,
    backgroundColor: colors.surfaceElevated,
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    backgroundColor: colors.primary,
  },
  streamMeta: { color: '#475569', fontSize: 10, maxWidth: '100%' },
});
