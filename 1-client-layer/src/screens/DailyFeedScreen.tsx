import React from 'react';
import { FlatList, StyleSheet, Text, View } from 'react-native';
import { NativeFeedAdCard } from '../components/NativeFeedAdCard';
import { QuizCard } from '../components/QuizCard';
import { VerticalVideoCard } from '../components/VerticalVideoCard';
import { enqueueTelemetry } from '../services/syncQueue';
import {
  DailyFeedResponse,
  FeedItem,
  QuestionItem,
  SubmitQuizPayload,
  SubmitQuizResult,
} from '../types/models';
import { colors, radius, spacing } from '../theme/tokens';

interface DailyFeedScreenProps {
  feed: DailyFeedResponse;
  userId: string;
  onTelemetryQueued: () => void;
  onEloUpdated: (newElo: number) => void;
}

export function DailyFeedScreen({
  feed,
  userId,
  onTelemetryQueued,
  onEloUpdated,
}: DailyFeedScreenProps) {
  const emitVideoTelemetry = (item: FeedItem, watchPct: number) => {
    enqueueTelemetry({
      event_id: `evt_vid_${Date.now()}`,
      user_id: userId,
      event_type: 'VIDEO_WATCHED',
      topic_id: item.topic_slug,
      entity_id: String(item.payload.video_id ?? item.card_id),
      metrics: { video_watch_pct: watchPct },
      timestamp: new Date().toISOString(),
    });
    onTelemetryQueued();
  };

  const handleQuizAttempted = (payload: SubmitQuizPayload, result: SubmitQuizResult) => {
    enqueueTelemetry({
      event_id: `evt_q_${Date.now()}`,
      user_id: userId,
      event_type: 'QUESTION_ATTEMPTED',
      topic_id: payload.topic_slug,
      entity_id: payload.question_id,
      metrics: {
        is_correct: result.is_correct,
        solve_time_ms: payload.total_solve_time_ms,
        time_to_first_tap_ms: payload.time_to_first_tap_ms,
        option_switches: payload.option_switches,
        hint_used: payload.hint_used,
      },
      timestamp: new Date().toISOString(),
    });
    onEloUpdated(result.user_elo_after);
    onTelemetryQueued();
  };

  const renderCard = ({ item }: { item: FeedItem }) => {
    if (item.card_type === 'VIDEO' || item.card_type === 'SHORTCUT_VIDEO') {
      return (
        <VerticalVideoCard
          title={String(item.payload.title ?? '1-Minute Visual Concept')}
          topicSlug={item.topic_slug}
          slotNumber={Number(item.payload.slot_number ?? 1)}
          durationSec={Number(item.payload.duration_sec ?? 55)}
          reason={item.payload.reason ? String(item.payload.reason) : undefined}
          hook={item.payload.hook ? String(item.payload.hook) : undefined}
          hlsUrl={item.payload.hls_url ? String(item.payload.hls_url) : undefined}
          isShortcut={item.card_type === 'SHORTCUT_VIDEO'}
          onTelemetry={(watchPct) => emitVideoTelemetry(item, watchPct)}
        />
      );
    }

    if (item.card_type === 'NATIVE_AD') {
      return (
        <NativeFeedAdCard
          headline={String(item.payload.headline ?? 'Unlock 2x Daily AI Speed Drills')}
          cta={String(item.payload.cta ?? 'Watch 15s Rewarded Ad')}
          network={String(item.payload.network ?? 'admob_meta_mediation')}
        />
      );
    }

    const q = item.payload as unknown as QuestionItem;
    return (
      <QuizCard
        question={q}
        userId={userId}
        isSpeedCheck={item.card_type === 'SPEED_CHECK'}
        fsrsIntervalDays={Number(item.payload.fsrs_interval_days ?? 3)}
        onAttempted={handleQuizAttempted}
      />
    );
  };

  const rm = feed.mix_breakdown.ROADMAP ?? 0;
  const sr = feed.mix_breakdown.SPACED_REPETITION ?? 0;
  const rem = feed.mix_breakdown.REMEDIATION ?? 0;
  const pref = feed.mix_breakdown.PREFERENCE ?? 0;
  const total = Math.max(1, rm + sr + rem + pref);

  const headerComponent = (
    <View style={styles.mixCard}>
      <View style={styles.mixTopRow}>
        <Text style={styles.mixTitle}>Today&apos;s Adaptive Mix</Text>
        <View style={styles.countChip}>
          <Text style={styles.countText}>{feed.items.length} cards</Text>
        </View>
      </View>

      {/* Color-coded 40/30/20/10 visual bar */}
      <View style={styles.segmentBar}>
        <View style={[styles.seg, { flex: rm / total, backgroundColor: colors.primary }]} />
        <View style={[styles.seg, { flex: sr / total, backgroundColor: colors.success }]} />
        <View style={[styles.seg, { flex: rem / total, backgroundColor: colors.accent }]} />
        <View style={[styles.seg, { flex: pref / total, backgroundColor: colors.purple }]} />
      </View>

      <View style={styles.legendRow}>
        <View style={styles.legendItem}>
          <View style={[styles.dot, { backgroundColor: colors.primary }]} />
          <Text style={styles.legendText}>{rm} Path</Text>
        </View>
        <View style={styles.legendItem}>
          <View style={[styles.dot, { backgroundColor: colors.success }]} />
          <Text style={styles.legendText}>{sr} Review</Text>
        </View>
        <View style={styles.legendItem}>
          <View style={[styles.dot, { backgroundColor: colors.accent }]} />
          <Text style={styles.legendText}>{rem} Drill</Text>
        </View>
        <View style={styles.legendItem}>
          <View style={[styles.dot, { backgroundColor: colors.purple }]} />
          <Text style={styles.legendText}>{pref} Boost</Text>
        </View>
      </View>
    </View>
  );

  return (
    <FlatList
      style={styles.container}
      data={feed.items}
      keyExtractor={(item) => item.card_id}
      renderItem={renderCard}
      ListHeaderComponent={headerComponent}
      contentContainerStyle={styles.listContent}
      showsVerticalScrollIndicator={false}
    />
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg },
  listContent: { padding: spacing.lg, gap: spacing.lg, paddingBottom: 28 },
  mixCard: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.md,
    gap: spacing.sm,
  },
  mixTopRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  mixTitle: { color: colors.text, fontSize: 14, fontWeight: '900' },
  countChip: {
    backgroundColor: colors.primarySoft,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: radius.pill,
  },
  countText: { color: colors.primary, fontSize: 10, fontWeight: '800' },
  segmentBar: {
    flexDirection: 'row',
    height: 7,
    borderRadius: 4,
    overflow: 'hidden',
    gap: 2,
  },
  seg: { height: '100%', borderRadius: 3 },
  legendRow: { flexDirection: 'row', justifyContent: 'space-between' },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: 5 },
  dot: { width: 7, height: 7, borderRadius: 4 },
  legendText: { color: colors.textMuted, fontSize: 11, fontWeight: '700' },
});
