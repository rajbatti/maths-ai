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

  return (
    <View style={styles.container}>
      <View style={styles.mixBar}>
        <Text style={styles.mixLabel}>
          Mix: {feed.mix_breakdown.ROADMAP ?? 0} Roadmap · {feed.mix_breakdown.SPACED_REPETITION ?? 0} FSRS ·{' '}
          {feed.mix_breakdown.REMEDIATION ?? 0} Drills · {feed.mix_breakdown.PREFERENCE ?? 0} Pref
        </Text>
      </View>
      <FlatList
        data={feed.items}
        keyExtractor={(item) => item.card_id}
        renderItem={renderCard}
        contentContainerStyle={styles.listContent}
        showsVerticalScrollIndicator={false}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg },
  mixBar: {
    marginHorizontal: spacing.lg,
    marginTop: spacing.md,
    backgroundColor: colors.surface,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: spacing.md,
    paddingVertical: 6,
    alignItems: 'center',
  },
  mixLabel: { color: colors.textMuted, fontSize: 11, fontWeight: '700' },
  listContent: { padding: spacing.lg, gap: spacing.lg, paddingBottom: 40 },
});
