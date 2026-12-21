export type TopicStatus = 'LOCKED' | 'IN_PROGRESS' | 'MASTERED';
export type QuestionArchetype = 'FOUNDATION' | 'DRILL' | 'TRAP' | 'HYBRID';
export type FeedCardType = 'VIDEO' | 'QUIZ' | 'SHORTCUT_VIDEO' | 'SPEED_CHECK' | 'NATIVE_AD';
export type FeedBucket = 'ROADMAP' | 'SPACED_REPETITION' | 'REMEDIATION' | 'PREFERENCE' | 'MONETIZATION';

export interface VideoSummary {
  video_id: string;
  slot_number: number;
  title: string;
  hls_url: string;
  duration_sec: number;
  captions_url?: string | null;
}

export interface TopicNode {
  slug: string;
  title: string;
  level_tier: number;
  target_time_sec: number;
  display_order: number;
  prereqs: string[];
  status: TopicStatus;
  elo_rating: number;
  avg_speed_ratio: number;
  accuracy_ema: number;
  attempts_count: number;
  videos: VideoSummary[];
}

export interface RoadmapResponse {
  user_id: string;
  active_topic_slug: string;
  mastered_count: number;
  total_topics: number;
  topics: TopicNode[];
}

export interface QuestionItem {
  question_id: string;
  topic_slug: string;
  archetype: QuestionArchetype;
  question_latex: string;
  options_json: Record<string, string>;
  correct_option?: string;
  solution_latex?: string;
  shortcut_latex?: string;
  elo_difficulty: number;
  target_time_sec: number;
}

export interface FeedItem {
  card_id: string;
  card_type: FeedCardType;
  bucket: FeedBucket;
  topic_slug: string;
  payload: Record<string, unknown>;
}

export interface DailyFeedResponse {
  user_id: string;
  generated_at: string;
  source: 'redis_cache' | 'realtime_computed';
  mix_breakdown: Record<string, number>;
  items: FeedItem[];
}

export interface TelemetryEvent {
  event_id: string;
  user_id: string;
  event_type: 'QUESTION_ATTEMPTED' | 'VIDEO_WATCHED' | 'SOLUTION_VIEWED' | 'FEED_SKIPPED';
  topic_id: string;
  entity_id: string;
  metrics: {
    is_correct?: boolean | null;
    solve_time_ms?: number | null;
    target_time_ms?: number | null;
    hint_used?: boolean | null;
    video_watch_pct?: number | null;
    time_to_first_tap_ms?: number | null;
    option_switches?: number | null;
  };
  timestamp: string;
}

export interface SubmitQuizPayload {
  user_id: string;
  topic_slug: string;
  question_id: string;
  selected_option: 'A' | 'B' | 'C' | 'D';
  time_to_first_tap_ms: number;
  total_solve_time_ms: number;
  option_switches: number;
  hint_used: boolean;
}

export interface SubmitQuizResult {
  is_correct: boolean;
  correct_option: string;
  solution_latex: string;
  shortcut_latex: string;
  user_elo_before: number;
  user_elo_after: number;
  question_elo_after: number;
  speed_ratio: number;
  actual_score: number;
  topic_status: string;
  newly_unlocked_topics: string[];
}
