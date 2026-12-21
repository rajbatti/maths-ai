import React from 'react';
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { RoadmapResponse, TopicNode } from '../types/models';
import { colors, radius, shadows, spacing } from '../theme/tokens';

interface RoadmapScreenProps {
  roadmap: RoadmapResponse;
  isOffline: boolean;
  onSelectTopic: (slug: string) => void;
}

const LEVEL_META: Record<number, { title: string; pace: string; color: string }> = {
  1: { title: 'Level 1 · Foundations', pace: '45–60s / Q', color: colors.primary },
  2: { title: 'Level 2 · Core Arithmetic', pace: '35–50s / Q', color: colors.success },
  3: { title: 'Level 3 · Advanced Math', pace: '40–60s / Q', color: colors.purple },
  4: { title: 'Level 4 · Pro / Exam Mode', pace: '20–35s / Q', color: colors.accent },
};

const VIDEO_LABELS = ['Concept', 'Shortcut', 'Basic', 'Trap'];

export function RoadmapScreen({ roadmap, isOffline, onSelectTopic }: RoadmapScreenProps) {
  const tiers = [1, 2, 3, 4];
  const overallPct = Math.round((roadmap.mastered_count / Math.max(roadmap.total_topics, 1)) * 100);

  const renderNode = (topic: TopicNode, isLastInTier: boolean, accentColor: string) => {
    const locked = topic.status === 'LOCKED';
    const mastered = topic.status === 'MASTERED';
    const active = !locked && !mastered;
    const gatePct = Math.min(100, Math.round((topic.attempts_count / 10) * 100));

    return (
      <View key={topic.slug} style={styles.nodeRow}>
        {/* Vertical skill-tree rail */}
        <View style={styles.railCol}>
          <View
            style={[
              styles.statusOrb,
              mastered && styles.orbMastered,
              active && { borderColor: accentColor, backgroundColor: `${accentColor}22` },
              locked && styles.orbLocked,
            ]}
          >
            <Ionicons
              name={mastered ? 'checkmark' : locked ? 'lock-closed' : 'play'}
              size={14}
              color={mastered ? colors.bg : locked ? colors.textMuted : accentColor}
              style={active ? { marginLeft: 1 } : undefined}
            />
          </View>
          {!isLastInTier ? (
            <View
              style={[
                styles.connector,
                mastered && { backgroundColor: colors.success },
              ]}
            />
          ) : null}
        </View>

        {/* Topic card */}
        <TouchableOpacity
          style={[
            styles.nodeCard,
            active && [styles.nodeActive, { borderColor: `${accentColor}88` }],
            mastered && styles.nodeMastered,
            locked && styles.nodeLocked,
          ]}
          onPress={() => onSelectTopic(topic.slug)}
          disabled={locked}
          activeOpacity={0.82}
        >
          <View style={styles.nodeHeader}>
            <Text style={styles.nodeTitle} numberOfLines={2}>
              {topic.title}
            </Text>
            <View style={styles.paceBadge}>
              <Ionicons name="stopwatch-outline" size={11} color={colors.accent} />
              <Text style={styles.targetTime}>{topic.target_time_sec}s</Text>
            </View>
          </View>

          {/* Mini mastery bar */}
          {!locked ? (
            <View style={styles.gateWrap}>
              <View style={styles.gateTrack}>
                <View
                  style={[
                    styles.gateFill,
                    { width: `${gatePct}%`, backgroundColor: mastered ? colors.success : accentColor },
                  ]}
                />
              </View>
              <Text style={styles.gateCount}>{topic.attempts_count}/10</Text>
            </View>
          ) : null}

          <View style={styles.metricsRow}>
            <Text style={styles.metric}>Elo {Math.round(topic.elo_rating)}</Text>
            <Text style={styles.metric}>Acc {Math.round(topic.accuracy_ema * 100)}%</Text>
            <Text style={styles.metric}>Speed {topic.avg_speed_ratio.toFixed(2)}x</Text>
          </View>

          <View style={styles.videoStrip}>
            {topic.videos.map((v, idx) => (
              <View
                key={v.video_id}
                style={[styles.videoPill, !locked && styles.videoPillActive]}
              >
                <Text style={[styles.videoPillText, !locked && { color: accentColor }]}>
                  {VIDEO_LABELS[idx] ?? `V${v.slot_number}`}
                </Text>
              </View>
            ))}
          </View>
        </TouchableOpacity>
      </View>
    );
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content} showsVerticalScrollIndicator={false}>
      {/* Hero Progress Card */}
      <View style={styles.heroCard}>
        <View style={styles.heroOrb} />
        <View style={styles.heroTop}>
          <View>
            <Text style={styles.heroEyebrow}>COMPETITIVE MATH PATH</Text>
            <Text style={styles.heroTitle}>Beginner → Exam Pro</Text>
          </View>
          <View style={[styles.statusPill, isOffline ? styles.offlinePill : styles.livePill]}>
            <Text style={styles.statusPillText}>{isOffline ? 'OFFLINE' : 'LIVE'}</Text>
          </View>
        </View>

        <View style={styles.heroProgressRow}>
          <View style={styles.heroTrack}>
            <View style={[styles.heroFill, { width: `${Math.max(6, overallPct)}%` }]} />
          </View>
          <Text style={styles.heroPct}>{overallPct}%</Text>
        </View>

        <Text style={styles.heroSub}>
          {roadmap.mastered_count} of {roadmap.total_topics} nodes mastered · Gate: ≥80% acc & ≤1.2× speed
        </Text>

        <TouchableOpacity
          style={styles.continueBtn}
          onPress={() => onSelectTopic(roadmap.active_topic_slug)}
          activeOpacity={0.85}
        >
          <Text style={styles.continueBtnText}>
            Practice {roadmap.active_topic_slug.replace(/-/g, ' ')}
          </Text>
          <Ionicons name="arrow-forward" size={16} color={colors.bg} />
        </TouchableOpacity>
      </View>

      {tiers.map((tier) => {
        const nodes = roadmap.topics.filter((t) => t.level_tier === tier);
        if (!nodes.length) return null;
        const meta = LEVEL_META[tier];
        return (
          <View key={tier} style={styles.tierSection}>
            <View style={styles.tierBanner}>
              <View style={[styles.tierDot, { backgroundColor: meta.color }]} />
              <Text style={[styles.tierTitle, { color: meta.color }]}>{meta.title}</Text>
              <Text style={styles.tierPace}>{meta.pace}</Text>
            </View>
            {nodes.map((node, idx) => renderNode(node, idx === nodes.length - 1, meta.color))}
          </View>
        );
      })}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg },
  content: { padding: spacing.lg, gap: spacing.lg, paddingBottom: 30 },
  heroCard: {
    backgroundColor: colors.surface,
    borderRadius: radius.xl,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    padding: spacing.lg,
    gap: spacing.md,
    overflow: 'hidden',
    ...shadows.card,
  },
  heroOrb: {
    position: 'absolute',
    width: 170,
    height: 170,
    borderRadius: 85,
    backgroundColor: colors.primary,
    opacity: 0.11,
    top: -70,
    right: -40,
  },
  heroTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start' },
  heroEyebrow: { color: colors.primary, fontSize: 10, fontWeight: '900', letterSpacing: 1.2 },
  heroTitle: { color: colors.text, fontSize: 22, fontWeight: '900', marginTop: 2 },
  statusPill: { paddingHorizontal: 9, paddingVertical: 4, borderRadius: radius.pill },
  livePill: { backgroundColor: colors.successSoft },
  offlinePill: { backgroundColor: colors.warningSoft },
  statusPillText: { color: colors.text, fontSize: 10, fontWeight: '900' },
  heroProgressRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  heroTrack: {
    flex: 1,
    height: 8,
    borderRadius: 4,
    backgroundColor: 'rgba(148,163,184,0.14)',
    overflow: 'hidden',
  },
  heroFill: { height: '100%', backgroundColor: colors.primary, borderRadius: 4 },
  heroPct: { color: colors.primary, fontSize: 12, fontWeight: '900' },
  heroSub: { color: colors.textMuted, fontSize: 12, fontWeight: '600' },
  continueBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    backgroundColor: colors.primary,
    borderRadius: radius.md,
    paddingVertical: 13,
    ...shadows.glowCyan,
  },
  continueBtnText: {
    color: colors.bg,
    fontSize: 14,
    fontWeight: '900',
    textTransform: 'capitalize',
  },
  tierSection: { gap: spacing.xs },
  tierBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginBottom: spacing.sm,
    marginTop: spacing.xs,
  },
  tierDot: { width: 8, height: 8, borderRadius: 4 },
  tierTitle: { fontSize: 13, fontWeight: '900', letterSpacing: 0.3, flex: 1 },
  tierPace: { color: colors.textMuted, fontSize: 11, fontWeight: '700' },
  nodeRow: { flexDirection: 'row', gap: spacing.md },
  railCol: { alignItems: 'center', width: 30 },
  statusOrb: {
    width: 30,
    height: 30,
    borderRadius: 15,
    borderWidth: 2,
    borderColor: colors.borderStrong,
    backgroundColor: colors.bgAlt,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 14,
  },
  orbMastered: { backgroundColor: colors.success, borderColor: colors.success },
  orbLocked: { opacity: 0.5 },
  connector: {
    width: 2,
    flex: 1,
    backgroundColor: colors.border,
    marginVertical: 2,
  },
  nodeCard: {
    flex: 1,
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.md,
    gap: spacing.sm,
    marginBottom: spacing.md,
  },
  nodeActive: { backgroundColor: colors.surfaceElevated, ...shadows.card },
  nodeMastered: { borderColor: 'rgba(52,211,153,0.45)' },
  nodeLocked: { opacity: 0.52 },
  nodeHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 },
  nodeTitle: { color: colors.text, fontSize: 15, fontWeight: '800', flex: 1 },
  paceBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 3,
    backgroundColor: colors.accentSoft,
    paddingHorizontal: 7,
    paddingVertical: 3,
    borderRadius: radius.pill,
  },
  targetTime: { color: colors.accent, fontSize: 11, fontWeight: '800' },
  gateWrap: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  gateTrack: {
    flex: 1,
    height: 5,
    borderRadius: 3,
    backgroundColor: 'rgba(148,163,184,0.14)',
    overflow: 'hidden',
  },
  gateFill: { height: '100%', borderRadius: 3 },
  gateCount: { color: colors.textSecondary, fontSize: 10, fontWeight: '800' },
  metricsRow: { flexDirection: 'row', justifyContent: 'space-between' },
  metric: { color: colors.textMuted, fontSize: 11, fontWeight: '700' },
  videoStrip: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  videoPill: {
    backgroundColor: colors.bgAlt,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: 7,
    paddingVertical: 3,
  },
  videoPillActive: {
    backgroundColor: 'rgba(15,23,42,0.85)',
  },
  videoPillText: { color: colors.textMuted, fontSize: 10, fontWeight: '800' },
});
