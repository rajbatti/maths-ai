/**
 * Ad Monetization Layer (Technical Design Document Section 2.1 & 9.1).
 * Mediates Meta Audience Network / Google AdMob placements while strictly enforcing
 * the Zero-Friction Rule:
 *   - Rewarded videos ONLY on voluntary unlocks (hints, shortcut videos, 2x drills, streak save)
 *   - Native ads ONLY between feed cards (every 6-8 cards)
 *   - NEVER interrupt an active quiz countdown timer
 */

export type RewardedPlacement =
  | 'unlock_extra_hint'
  | 'unlock_shortcut_video'
  | 'unlock_2x_daily_drills'
  | 'save_streak';

export interface AdResult {
  completed: boolean;
  network: 'admob' | 'meta_audience_network' | 'dev_stub';
  placement: RewardedPlacement;
}

export function canShowInterstitial(isQuizTimerRunning: boolean): boolean {
  // Zero-Friction Rule (Section 9.1): Never interrupt an active quiz timer.
  return !isQuizTimerRunning;
}

export async function showRewardedVideo(placement: RewardedPlacement): Promise<AdResult> {
  // Replace with react-native-google-mobile-ads / Meta Audience Network mediation SDK call in native builds.
  await new Promise((resolve) => setTimeout(resolve, 600));
  return {
    completed: true,
    network: 'dev_stub',
    placement,
  };
}
