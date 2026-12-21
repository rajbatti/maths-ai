import React from 'react';
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { RoadmapResponse, TopicNode } from '../types/models';
import { colors, radius, spacing } from '../theme/tokens';

interface RoadmapScreenProps {
  roadmap: RoadmapResponse;
  isOffline: boolean;
  onSelectTopic: (slug: string) => void;
}

const LEVEL_NAMES: Record<number, string> = {
  1: 'Level 1 · Foundations (45–60s/Q)',
  2: 'Level 2 · Core Arithmetic (35–50s/Q)',
  3: 'Level 3 · Advanced Math (40–60s/Q)',
  4: 'Level 4 · Pro / Exam Mode (20–35s/Q)',
};

export function RoadmapScreen({ roadmap, isOffline, onSelectTopic }: RoadmapScreenProps) {
  const tiers = [1, 2, 3, 4];

  const renderNode = (topic: TopicNode) => {
    const locked = topic.status === 'LOCKED';
    const mastered = topic.status === 'MASTERED';
    const iconName = mastered ? 'checkmark-circle' : locked ? 'lock-closed' : 'play-circle';
    const iconColor = mastered ? colors.success : locked ? colors.textMuted : colors.primary;

    return (
      <TouchableOpacity
        key={topic.slug}
        style={[
          styles.nodeCard,
          mastered && styles.nodeMastered,
          !locked && !mastered && styles.nodeActive,
          locked && styles.nodeLocked,
        ]}
        onPress={() => onSelectTopic(topic.slug)}
        disabled={locked}
        activeOpacity={0.8}
      >
        <View style={styles.nodeHeader}>
          <View style={styles.nodeTitleRow}>
            <Ionicons name={iconName} size={22} color={iconColor} />
            <Text style={styles.nodeTitle}>{topic.title}</Text>
          </View>
          <Text style={styles.targetTime}>{topic.target_time_sec}s</Text>
        </View>

        <View style={styles.metricsRow}>
          <Text style={styles.metric}>Elo {Math.round(topic.elo_rating)}</Text>
          <Text style={styles.metric}>Acc {Math.round(topic.accuracy_ema * 100)}%</Text>
          <Text style={styles.metric}>Speed {topic.avg_speed_ratio.toFixed(2)}x</Text>
          <Text style={styles.metric}>{topic.attempts_count}/10 Qs</Text>
        </View>

        <View style={styles.videoStrip}>
          {topic.videos.map((v) => (
            <View key={v.video_id} style={styles.videoDot}>
              <Text style={styles.videoDotText}>V{v.slot_number}</Text>
            </View>
          ))}
          <Text style={styles.gateHint}>
            {mastered ? 'Gate Cleared' : locked ? 'Requires prereq mastery' : 'Gate: ≥80% acc & ≤1.2x speed'}
          </Text>
        </View>
      </TouchableOpacity>
    );
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.summaryCard}>
        <View style={styles.summaryTop}>
          <Text style={styles.summaryTitle}>Sequential DAG Roadmap</Text>
          <View style={[styles.modePill, isOffline ? styles.offlinePill : styles.livePill]}>
            <Text style={styles.modePillText}>{isOffline ? 'OFFLINE CACHE' : 'LIVE API'}</Text>
          </View>
        </View>
        <Text style={styles.summarySub}>
          Mastered {roadmap.mastered_count} / {roadmap.total_topics} nodes · Active:{' '}
          {roadmap.active_topic_slug.replace(/-/g, ' ')}
        </Text>
      </View>

      {tiers.map((tier) => {
        const nodes = roadmap.topics.filter((t) => t.level_tier === tier);
        if (!nodes.length) return null;
        return (
          <View key={tier} style={styles.tierSection}>
            <Text style={styles.tierHeader}>{LEVEL_NAMES[tier]}</Text>
            {nodes.map(renderNode)}
          </View>
        );
      })}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg },
  content: { padding: spacing.lg, gap: spacing.lg, paddingBottom: 40 },
  summaryCard: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.lg,
    gap: 6,
  },
  summaryTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  summaryTitle: { color: colors.text, fontSize: 18, fontWeight: '800' },
  summarySub: { color: colors.textMuted, fontSize: 13, textTransform: 'capitalize' },
  modePill: { paddingHorizontal: 8, paddingVertical: 3, borderRadius: radius.pill },
  livePill: { backgroundColor: colors.successBg },
  offlinePill: { backgroundColor: colors.warningBg },
  modePillText: { color: colors.text, fontSize: 10, fontWeight: '800' },
  tierSection: { gap: spacing.sm },
  tierHeader: { color: colors.primary, fontSize: 13, fontWeight: '800', letterSpacing: 0.4, marginTop: 4 },
  nodeCard: {
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.md,
    gap: spacing.sm,
  },
  nodeActive: { borderColor: colors.primary, backgroundColor: colors.surfaceElevated },
  nodeMastered: { borderColor: colors.success },
  nodeLocked: { opacity: 0.55 },
  nodeHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  nodeTitleRow: { flexDirection: 'row', alignItems: 'center', gap: 8, flex: 1 },
  nodeTitle: { color: colors.text, fontSize: 15, fontWeight: '700', flexShrink: 1 },
  targetTime: { color: colors.accent, fontSize: 12, fontWeight: '700' },
  metricsRow: { flexDirection: 'row', justifyContent: 'space-between' },
  metric: { color: colors.textMuted, fontSize: 11, fontWeight: '600' },
  videoStrip: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  videoDot: {
    backgroundColor: colors.bg,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: 6,
    paddingVertical: 2,
  },
  videoDotText: { color: colors.primary, fontSize: 10, fontWeight: '800' },
  gateHint: { color: colors.textMuted, fontSize: 11, marginLeft: 'auto' },
});
