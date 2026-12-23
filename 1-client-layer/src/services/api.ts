import Constants from 'expo-constants';
import { OFFLINE_DAILY_FEED, OFFLINE_ROADMAP } from '../data/fallbackData';
import {
  DailyFeedResponse,
  RoadmapResponse,
  SubmitQuizPayload,
  SubmitQuizResult,
  TelemetryEvent,
} from '../types/models';
import { AuthSession, getActiveBearerToken } from './auth';

const DEFAULT_API =
  (Constants.expoConfig?.extra?.apiUrl as string | undefined) ?? 'http://localhost:8000';

export const API_BASE_URL = process.env.EXPO_PUBLIC_API_URL ?? DEFAULT_API;

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 3000);
  try {
    const token = getActiveBearerToken();
    const res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(init?.headers ?? {}),
      },
      signal: controller.signal,
    });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timeout);
  }
}

export async function getRoadmap(userId: string): Promise<{ data: RoadmapResponse; offline: boolean }> {
  try {
    const data = await fetchJson<RoadmapResponse>(`/v1/roadmap?user_id=${encodeURIComponent(userId)}`);
    return { data, offline: false };
  } catch {
    return { data: OFFLINE_ROADMAP, offline: true };
  }
}

export async function getDailyFeed(userId: string): Promise<{ data: DailyFeedResponse; offline: boolean }> {
  try {
    const data = await fetchJson<DailyFeedResponse>(`/v1/feed/daily?user_id=${encodeURIComponent(userId)}`);
    return { data, offline: false };
  } catch {
    return { data: OFFLINE_DAILY_FEED, offline: true };
  }
}

export async function submitQuizAnswer(
  payload: SubmitQuizPayload,
  fallbackQuestion?: { correct_option?: string; solution_latex?: string; shortcut_latex?: string; target_time_sec?: number }
): Promise<SubmitQuizResult> {
  try {
    return await fetchJson<SubmitQuizResult>('/v1/quiz/submit', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  } catch {
    const correctOption = fallbackQuestion?.correct_option ?? 'A';
    const isCorrect = payload.selected_option === correctOption;
    const targetSec = fallbackQuestion?.target_time_sec ?? 45;
    const speedRatio = Number((payload.total_solve_time_ms / 1000 / targetSec).toFixed(2));
    const sActual = isCorrect
      ? speedRatio <= 1
        ? 1
        : Math.max(0.65, 1 - 0.15 * (speedRatio - 1))
      : 0;
    const delta = Math.round(32 * (sActual - 0.5));
    return {
      is_correct: isCorrect,
      correct_option: correctOption,
      solution_latex: fallbackQuestion?.solution_latex ?? 'Offline mode: review steps when back online.',
      shortcut_latex: fallbackQuestion?.shortcut_latex ?? 'Shortcut cached locally.',
      user_elo_before: 1000,
      user_elo_after: 1000 + delta,
      question_elo_after: 1000 - Math.round(delta * 0.35),
      speed_ratio: speedRatio,
      actual_score: Number(sActual.toFixed(2)),
      topic_status: 'IN_PROGRESS',
      newly_unlocked_topics: [],
    };
  }
}

export async function exchangeGoogleToken(params: {
  idToken?: string;
  accessToken?: string;
}): Promise<AuthSession> {
  const data = await fetchJson<{
    user_id: string;
    email: string;
    name: string;
    avatar_url: string;
    token: string;
  }>('/v1/auth/google', {
    method: 'POST',
    body: JSON.stringify({
      id_token: params.idToken,
      access_token: params.accessToken,
    }),
  });
  return {
    user_id: data.user_id,
    email: data.email,
    name: data.name,
    avatar_url: data.avatar_url,
    token: data.token,
    isGuest: false,
  };
}

export async function flushTelemetryBatch(events: TelemetryEvent[]): Promise<boolean> {
  if (!events.length) return true;
  try {
    await fetchJson('/v1/telemetry', {
      method: 'POST',
      body: JSON.stringify(events),
    });
    return true;
  } catch {
    return false;
  }
}
