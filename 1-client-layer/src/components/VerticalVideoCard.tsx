import React, { useEffect, useRef, useState } from 'react';
import { Animated, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { colors, radius, shadows, spacing } from '../theme/tokens';

interface VerticalVideoCardProps {
  title: string;
  topicSlug: string;
  slotNumber?: number;
  durationSec?: number;
  reason?: string;
  hook?: string;
  hlsUrl?: string;
  isShortcut?: boolean;
  fullScreen?: boolean;
  isActive?: boolean;
  onTelemetry: (watchPct: number, rewatches: number) => void;
}

const BEATS = [
  { label: 'Hook', range: '0–5s', pct: 0.1 },
  { label: 'Setup', range: '5–15s', pct: 0.28 },
  { label: 'Shortcut', range: '15–45s', pct: 0.8 },
  { label: 'Rule', range: '45–58s', pct: 1.0 },
];

export function VerticalVideoCard({
  title,
  topicSlug,
  slotNumber = 1,
  durationSec = 55,
  reason,
  hook,
  hlsUrl,
  isShortcut = false,
  fullScreen = false,
  isActive = true,
  onTelemetry,
}: VerticalVideoCardProps) {
  const [playing, setPlaying] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [rewatches, setRewatches] = useState(0);
  const [liked, setLiked] = useState(false);
  const [saved, setSaved] = useState(false);
  const [audioLang, setAudioLang] = useState<'en' | 'hinglish'>('hinglish');
  const reportedRef = useRef(false);
  const pulseAnim = useRef(new Animated.Value(1)).current;

  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulseAnim, { toValue: 1.12, duration: 900, useNativeDriver: true }),
        Animated.timing(pulseAnim, { toValue: 1.0, duration: 900, useNativeDriver: true }),
      ])
    );
    if (!playing) {
      loop.start();
    } else {
      pulseAnim.setValue(1);
    }
    return () => loop.stop();
  }, [playing, pulseAnim]);

  useEffect(() => {
    if (!isActive && playing) {
      setPlaying(false);
    } else if (isActive && fullScreen && elapsed < durationSec) {
      setPlaying(true);
    }
  }, [isActive, fullScreen]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!playing || !isActive) return;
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
  const activeIdx = Math.max(
    0,
    BEATS.findIndex((b) => pct / 100 <= b.pct)
  );
  const activeBeat = BEATS[activeIdx] ?? BEATS[BEATS.length - 1];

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
    <View style={[styles.card, fullScreen && styles.cardFull, isShortcut && styles.cardShortcut]}>
      <View style={[styles.stage, fullScreen && styles.stageFull]}>
        {/* Ambient decorative glow orbs (pure RN — zero extra deps) */}
        <View style={[styles.orbTop, isShortcut ? styles.orbAmber : styles.orbCyan]} />
        <View style={[styles.orbBottom, isShortcut ? styles.orbCyan : styles.orbPurple]} />

        {/* Top overlay pills */}
        <View style={styles.topOverlay}>
          <View style={[styles.badge, isShortcut ? styles.badgeAmber : styles.badgeCyan]}>
            <Ionicons name={isShortcut ? 'flash' : 'videocam'} size={12} color={colors.bg} />
            <Text style={styles.badgeText}>
              {isShortcut ? '10s SHORTCUT REEL' : `MANIM · LESSON ${slotNumber}`}
            </Text>
          </View>
          <View style={styles.topRightGroup}>
            <View style={styles.langToggle}>
              <TouchableOpacity
                style={[styles.langBtn, audioLang === 'hinglish' && styles.langBtnActive]}
                onPress={() => setAudioLang('hinglish')}
              >
                <Text style={[styles.langText, audioLang === 'hinglish' && styles.langTextActive]}>
                  Hinglish
                </Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={[styles.langBtn, audioLang === 'en' && styles.langBtnActive]}
                onPress={() => setAudioLang('en')}
              >
                <Text style={[styles.langText, audioLang === 'en' && styles.langTextActive]}>
                  EN
                </Text>
              </TouchableOpacity>
            </View>
            <View style={styles.durationChip}>
              <Ionicons name="time-outline" size={12} color={colors.textSecondary} />
              <Text style={styles.durationText}>{durationSec - elapsed}s</Text>
            </View>
          </View>
        </View>

        {reason ? (
          <View style={styles.reasonChip}>
            <Ionicons name="trending-up" size={12} color={colors.warning} />
            <Text style={styles.reasonText}>Recommended · {reason}</Text>
          </View>
        ) : null}

        {/* Center hero area + Reels-style right action rail */}
        <View style={styles.centerRow}>
          <View style={styles.centerContent}>
            <Text style={[styles.topicTag, isShortcut && { color: colors.accent }]}>
              {topicSlug.replace(/-/g, ' ').toUpperCase()}
            </Text>
            <Text style={styles.title}>{title}</Text>
            <Text style={styles.hookText}>
              {hook ?? 'Visual 9:16 derivation synced with voiceover and exam shortcut.'}
            </Text>

            <View style={styles.playWrap}>
              {!playing ? (
                <Animated.View
                  style={[
                    styles.pulseRing,
                    isShortcut ? styles.ringAmber : styles.ringCyan,
                    { transform: [{ scale: pulseAnim }] },
                  ]}
                />
              ) : null}
              <TouchableOpacity
                style={[styles.playBtn, isShortcut ? styles.playAmber : styles.playCyan]}
                onPress={handleTogglePlay}
                activeOpacity={0.85}
              >
                <Ionicons
                  name={playing ? 'pause' : elapsed >= durationSec ? 'refresh' : 'play'}
                  size={30}
                  color={colors.bg}
                  style={!playing && elapsed < durationSec ? { marginLeft: 3 } : undefined}
                />
              </TouchableOpacity>
            </View>
          </View>

          {/* TikTok/Reels style vertical action rail */}
          <View style={styles.actionRail}>
            <TouchableOpacity style={styles.railBtn} onPress={() => setLiked((v) => !v)}>
              <Ionicons
                name={liked ? 'heart' : 'heart-outline'}
                size={22}
                color={liked ? colors.danger : colors.textSecondary}
              />
              <Text style={styles.railLabel}>{liked ? 'Saved' : 'Like'}</Text>
            </TouchableOpacity>
            <TouchableOpacity style={styles.railBtn} onPress={() => setSaved((v) => !v)}>
              <Ionicons
                name={saved ? 'bookmark' : 'bookmark-outline'}
                size={20}
                color={saved ? colors.accent : colors.textSecondary}
              />
              <Text style={styles.railLabel}>Pin</Text>
            </TouchableOpacity>
            <TouchableOpacity
              style={styles.railBtn}
              onPress={() => {
                setElapsed(0);
                setRewatches((r) => r + 1);
                setPlaying(true);
              }}
            >
              <Ionicons name="repeat" size={20} color={colors.textSecondary} />
              <Text style={styles.railLabel}>{rewatches > 0 ? `${rewatches}x` : 'Replay'}</Text>
            </TouchableOpacity>
          </View>
        </View>

        {/* Chapter beat chips */}
        <View style={styles.captionBar}>
          <Ionicons name="volume-high-outline" size={13} color={colors.primary} />
          <Text style={styles.captionText} numberOfLines={2}>
            {audioLang === 'hinglish'
              ? `Hinglish: ${activeBeat.label} — "Clean base lo, cancellation spot karo aur 10s mein answer!"`
              : `English: ${activeBeat.label} — "Pick a clean base, cancel fast, and solve in 10s!"`}
          </Text>
        </View>

        <View style={styles.beatsRow}>
          {BEATS.map((beat, idx) => {
            const active = idx === activeIdx && elapsed > 0;
            const done = idx < activeIdx || elapsed >= durationSec;
            return (
              <View
                key={beat.label}
                style={[
                  styles.beatChip,
                  active && styles.beatChipActive,
                  done && styles.beatChipDone,
                ]}
              >
                <Text style={[styles.beatChipText, (active || done) && { color: colors.text }]}>
                  {beat.label}
                </Text>
              </View>
            );
          })}
        </View>

        {/* Progress bar */}
        <View style={styles.progressTrack}>
          <View
            style={[
              styles.progressFill,
              isShortcut ? { backgroundColor: colors.accent } : { backgroundColor: colors.primary },
              { width: `${pct}%` },
            ]}
          />
        </View>

        <View style={styles.footerMeta}>
          <Text style={styles.footerText}>
            {playing ? `Now: ${activeBeat.label} (${activeBeat.range})` : elapsed >= durationSec ? 'Completed · Tap to rewatch' : 'Tap play · 60s visual shortcut'}
          </Text>
          <Text style={styles.footerPct}>{pct}%</Text>
        </View>

        {hlsUrl ? (
          <Text style={styles.streamTag} numberOfLines={1}>
            HLS ({audioLang}) · {hlsUrl.replace('/master.m3u8', `/${audioLang}/master.m3u8`)}
          </Text>
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: radius.xl,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    backgroundColor: colors.surface,
    overflow: 'hidden',
    ...shadows.card,
  },
  cardFull: {
    flex: 1,
  },
  cardShortcut: {
    borderColor: 'rgba(251, 191, 36, 0.35)',
  },
  stage: {
    padding: spacing.lg,
    backgroundColor: '#070D1B',
    minHeight: 330,
    justifyContent: 'space-between',
    gap: spacing.md,
    overflow: 'hidden',
  },
  stageFull: {
    flex: 1,
    paddingTop: spacing.xl + 18,
  },
  orbTop: {
    position: 'absolute',
    width: 190,
    height: 190,
    borderRadius: 95,
    top: -70,
    left: -50,
    opacity: 0.14,
  },
  orbBottom: {
    position: 'absolute',
    width: 210,
    height: 210,
    borderRadius: 105,
    bottom: -90,
    right: -60,
    opacity: 0.12,
  },
  orbCyan: { backgroundColor: colors.primary },
  orbAmber: { backgroundColor: colors.accent },
  orbPurple: { backgroundColor: colors.purple },
  topOverlay: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  badge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: radius.pill,
  },
  badgeCyan: { backgroundColor: colors.primary },
  badgeAmber: { backgroundColor: colors.accent },
  badgeText: { color: colors.bg, fontSize: 10, fontWeight: '900', letterSpacing: 0.5 },
  topRightGroup: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  langToggle: {
    flexDirection: 'row',
    backgroundColor: 'rgba(15,23,42,0.85)',
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radius.pill,
    padding: 2,
  },
  langBtn: {
    paddingHorizontal: 7,
    paddingVertical: 3,
    borderRadius: radius.pill,
  },
  langBtnActive: {
    backgroundColor: colors.primary,
  },
  langText: {
    color: colors.textMuted,
    fontSize: 9,
    fontWeight: '800',
  },
  langTextActive: {
    color: colors.bg,
  },
  captionBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
    backgroundColor: 'rgba(15,23,42,0.78)',
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.md,
    paddingHorizontal: 10,
    paddingVertical: 7,
  },
  captionText: {
    flex: 1,
    color: colors.textSecondary,
    fontSize: 11,
    fontWeight: '600',
    lineHeight: 16,
  },
  durationChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: 'rgba(15,23,42,0.75)',
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: radius.pill,
  },
  durationText: { color: colors.textSecondary, fontSize: 11, fontWeight: '700' },
  reasonChip: {
    alignSelf: 'flex-start',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    backgroundColor: colors.warningSoft,
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: radius.pill,
  },
  reasonText: { color: colors.warning, fontSize: 11, fontWeight: '700' },
  centerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    paddingVertical: spacing.sm,
  },
  centerContent: {
    flex: 1,
    alignItems: 'center',
    gap: spacing.sm,
  },
  topicTag: {
    color: colors.primary,
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 1.5,
  },
  title: {
    color: colors.text,
    fontSize: 20,
    fontWeight: '900',
    textAlign: 'center',
    lineHeight: 26,
  },
  hookText: {
    color: colors.textSecondary,
    fontSize: 13,
    textAlign: 'center',
    lineHeight: 19,
    paddingHorizontal: spacing.xs,
  },
  playWrap: {
    marginTop: spacing.md,
    width: 82,
    height: 82,
    alignItems: 'center',
    justifyContent: 'center',
  },
  pulseRing: {
    position: 'absolute',
    width: 82,
    height: 82,
    borderRadius: 41,
    borderWidth: 2,
    opacity: 0.45,
  },
  ringCyan: { borderColor: colors.primary },
  ringAmber: { borderColor: colors.accent },
  playBtn: {
    width: 64,
    height: 64,
    borderRadius: 32,
    alignItems: 'center',
    justifyContent: 'center',
  },
  playCyan: { backgroundColor: colors.primary, ...shadows.glowCyan },
  playAmber: { backgroundColor: colors.accent, ...shadows.glowAmber },
  actionRail: {
    alignItems: 'center',
    gap: 14,
  },
  railBtn: { alignItems: 'center', gap: 2 },
  railLabel: { color: colors.textMuted, fontSize: 10, fontWeight: '700' },
  beatsRow: {
    flexDirection: 'row',
    gap: 6,
  },
  beatChip: {
    flex: 1,
    alignItems: 'center',
    paddingVertical: 5,
    borderRadius: radius.sm,
    backgroundColor: 'rgba(148,163,184,0.08)',
    borderWidth: 1,
    borderColor: 'transparent',
  },
  beatChipActive: {
    backgroundColor: colors.primarySoft,
    borderColor: colors.primary,
  },
  beatChipDone: {
    backgroundColor: colors.successSoft,
  },
  beatChipText: { color: colors.textMuted, fontSize: 10, fontWeight: '800' },
  progressTrack: {
    height: 5,
    borderRadius: 3,
    backgroundColor: 'rgba(148,163,184,0.16)',
    overflow: 'hidden',
  },
  progressFill: { height: '100%', borderRadius: 3 },
  footerMeta: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  footerText: { color: colors.textMuted, fontSize: 11, fontWeight: '600' },
  footerPct: { color: colors.textSecondary, fontSize: 11, fontWeight: '800' },
  streamTag: { color: '#334155', fontSize: 9 },
});
