import React, { useCallback, useMemo, useRef, useState } from 'react';
import {
  FlatList,
  LayoutChangeEvent,
  StyleSheet,
  Text,
  View,
  ViewToken,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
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

const BUCKET_LABEL: Record<string, { text: string; color: string }> = {
  ROADMAP: { text: 'PATH', color: colors.primary },
  SPACED_REPETITION: { text: 'REVIEW', color: colors.success },
  REMEDIATION: { text: 'SHORTCUT', color: colors.accent },
  PREFERENCE: { text: 'BOOST', color: colors.purple },
  MONETIZATION: { text: 'POWER-UP', color: colors.warning },
};

/**
 * Interleaves reels/shortcut videos and questions so users experience
 * a rhythmic Reel -> Question -> Shortcut Reel -> Question swipe flow.
 */
function interleaveReelsAndQuestions(items: FeedItem[]): FeedItem[] {
  const reels = items.filter((i) => i.card_type === 'VIDEO' || i.card_type === 'SHORTCUT_VIDEO');
  const quizzes = items.filter((i) => i.card_type === 'QUIZ' || i.card_type === 'SPEED_CHECK');
  const ads = items.filter((i) => i.card_type === 'NATIVE_AD');

  const out: FeedItem[] = [];
  let r = 0;
  let q = 0;
  while (r < reels.length || q < quizzes.length) {
    if (r < reels.length) out.push(reels[r++]);
    if (q < quizzes.length) out.push(quizzes[q++]);
    if (q < quizzes.length && r >= reels.length) out.push(quizzes[q++]);
  }
  if (ads.length > 0) {
    const pos = Math.min(6, out.length);
    out.splice(pos, 0, ads[0]);
    for (let i = 1; i < ads.length; i++) out.push(ads[i]);
  }
  return out;
}

export function DailyFeedScreen({
  feed,
  userId,
  onTelemetryQueued,
  onEloUpdated,
}: DailyFeedScreenProps) {
  const [pageHeight, setPageHeight] = useState<number>(620);
  const [activeIndex, setActiveIndex] = useState<number>(0);

  const orderedItems = useMemo(() => interleaveReelsAndQuestions(feed.items), [feed.items]);

  const onLayout = (e: LayoutChangeEvent) => {
    const h = Math.round(e.nativeEvent.layout.height);
    if (h > 100 && h !== pageHeight) setPageHeight(h);
  };

  const viewabilityConfig = useRef({ itemVisiblePercentThreshold: 60 }).current;
  const onViewableItemsChanged = useCallback(
    ({ viewableItems }: { viewableItems: ViewToken[] }) => {
      const first = viewableItems.find((v) => v.isViewable && typeof v.index === 'number');
      if (first && typeof first.index === 'number') {
        setActiveIndex(first.index);
      }
    },
    []
  );
  const viewabilityRef = useRef(onViewableItemsChanged);
  viewabilityRef.current = onViewableItemsChanged;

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

  const renderPage = ({ item, index }: { item: FeedItem; index: number }) => {
    const isActive = index === activeIndex;
    const isLast = index === orderedItems.length - 1;

    return (
      <View style={[styles.page, { height: pageHeight }]}>
        {item.card_type === 'VIDEO' || item.card_type === 'SHORTCUT_VIDEO' ? (
          <VerticalVideoCard
            fullScreen
            isActive={isActive}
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
        ) : item.card_type === 'NATIVE_AD' ? (
          <NativeFeedAdCard
            fullScreen
            headline={String(item.payload.headline ?? 'Unlock 2x Daily AI Speed Drills')}
            cta={String(item.payload.cta ?? 'Watch 15s Rewarded Ad')}
            network={String(item.payload.network ?? 'admob_meta_mediation')}
          />
        ) : (
          <QuizCard
            fullScreen
            isActive={isActive}
            question={item.payload as unknown as QuestionItem}
            userId={userId}
            isSpeedCheck={item.card_type === 'SPEED_CHECK'}
            fsrsIntervalDays={Number(item.payload.fsrs_interval_days ?? 3)}
            onAttempted={handleQuizAttempted}
          />
        )}

        {/* Subtle bottom swipe cue (like Instagram Reels) */}
        {!isLast ? (
          <View style={styles.swipeCue} pointerEvents="none">
            <Ionicons name="chevron-up" size={14} color="rgba(203,213,225,0.75)" />
            <Text style={styles.swipeText}>Swipe for next</Text>
          </View>
        ) : (
          <View style={styles.swipeCue} pointerEvents="none">
            <Ionicons name="checkmark-done" size={14} color={colors.success} />
            <Text style={[styles.swipeText, { color: colors.success }]}>Daily mix complete!</Text>
          </View>
        )}
      </View>
    );
  };

  const currentItem = orderedItems[activeIndex];
  const bucketMeta = currentItem ? BUCKET_LABEL[currentItem.bucket] ?? BUCKET_LABEL.ROADMAP : BUCKET_LABEL.ROADMAP;

  return (
    <View style={styles.container} onLayout={onLayout}>
      <FlatList
        data={orderedItems}
        keyExtractor={(item) => item.card_id}
        renderItem={renderPage}
        pagingEnabled
        snapToInterval={pageHeight}
        snapToAlignment="start"
        decelerationRate="fast"
        disableIntervalMomentum
        showsVerticalScrollIndicator={false}
        getItemLayout={(_, index) => ({
          length: pageHeight,
          offset: pageHeight * index,
          index,
        })}
        viewabilityConfig={viewabilityConfig}
        onViewableItemsChanged={(info) => viewabilityRef.current(info)}
        windowSize={3}
        initialNumToRender={2}
        maxToRenderPerBatch={2}
      />

      {/* Minimal floating reel progress HUD (top-right, doesn't steal vertical space) */}
      <View style={styles.hudRow} pointerEvents="none">
        <View style={[styles.hudPill, { borderColor: `${bucketMeta.color}66` }]}>
          <View style={[styles.hudDot, { backgroundColor: bucketMeta.color }]} />
          <Text style={[styles.hudText, { color: bucketMeta.color }]}>{bucketMeta.text}</Text>
        </View>
        <View style={styles.hudCounter}>
          <Text style={styles.hudCounterText}>
            {activeIndex + 1} / {orderedItems.length}
          </Text>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg },
  page: {
    width: '100%',
    paddingHorizontal: spacing.md,
    paddingTop: spacing.sm,
    paddingBottom: spacing.xs,
    justifyContent: 'space-between',
  },
  hudRow: {
    position: 'absolute',
    top: spacing.md,
    right: spacing.lg,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    zIndex: 20,
  },
  hudPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    backgroundColor: 'rgba(6,10,19,0.78)',
    borderWidth: 1,
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: radius.pill,
  },
  hudDot: { width: 6, height: 6, borderRadius: 3 },
  hudText: { fontSize: 10, fontWeight: '900', letterSpacing: 0.6 },
  hudCounter: {
    backgroundColor: 'rgba(6,10,19,0.78)',
    borderWidth: 1,
    borderColor: colors.borderStrong,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: radius.pill,
  },
  hudCounterText: { color: colors.textSecondary, fontSize: 10, fontWeight: '800' },
  swipeCue: {
    alignItems: 'center',
    justifyContent: 'center',
    flexDirection: 'row',
    gap: 4,
    paddingVertical: 4,
  },
  swipeText: {
    color: 'rgba(203,213,225,0.7)',
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.4,
  },
});
