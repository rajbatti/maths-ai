import React, { useEffect, useRef, useState } from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { showRewardedVideo } from '../services/ads';
import { submitQuizAnswer } from '../services/api';
import { QuestionItem, SubmitQuizPayload, SubmitQuizResult } from '../types/models';
import { colors, radius, spacing } from '../theme/tokens';
import { MathText } from './MathText';

interface QuizCardProps {
  question: QuestionItem;
  userId: string;
  isSpeedCheck?: boolean;
  fsrsIntervalDays?: number;
  onAttempted: (payload: SubmitQuizPayload, result: SubmitQuizResult) => void;
}

/**
 * Timed Quiz Runner (Technical Design Document Section 2.1).
 * Captures millisecond-accurate time_to_first_tap_ms, total_solve_time_ms,
 * option_switches, and hint_used. Never interrupts an active timer with ads.
 */
export function QuizCard({
  question,
  userId,
  isSpeedCheck = false,
  fsrsIntervalDays,
  onAttempted,
}: QuizCardProps) {
  const startTimeRef = useRef<number>(Date.now());
  const firstTapMsRef = useRef<number | null>(null);
  const [selected, setSelected] = useState<'A' | 'B' | 'C' | 'D' | null>(null);
  const [switches, setSwitches] = useState(0);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [hintUnlocked, setHintUnlocked] = useState(false);
  const [loadingHint, setLoadingHint] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<SubmitQuizResult | null>(null);

  useEffect(() => {
    if (result) return;
    const id = setInterval(() => {
      setElapsedSec(Math.floor((Date.now() - startTimeRef.current) / 1000));
    }, 250);
    return () => clearInterval(id);
  }, [result]);

  const remaining = Math.max(0, question.target_time_sec - elapsedSec);
  const timerColor = remaining <= 10 ? colors.danger : remaining <= 20 ? colors.warning : colors.success;

  const handleSelect = (opt: 'A' | 'B' | 'C' | 'D') => {
    if (result) return;
    if (firstTapMsRef.current === null) {
      firstTapMsRef.current = Date.now() - startTimeRef.current;
    }
    if (selected !== null && selected !== opt) {
      setSwitches((s) => s + 1);
    }
    setSelected(opt);
  };

  const handleUnlockHint = async () => {
    setLoadingHint(true);
    const ad = await showRewardedVideo('unlock_extra_hint');
    setLoadingHint(false);
    if (ad.completed) setHintUnlocked(true);
  };

  const handleSubmit = async () => {
    if (!selected || submitting || result) return;
    setSubmitting(true);
    const totalMs = Date.now() - startTimeRef.current;
    const payload: SubmitQuizPayload = {
      user_id: userId,
      topic_slug: question.topic_slug,
      question_id: question.question_id,
      selected_option: selected,
      time_to_first_tap_ms: firstTapMsRef.current ?? totalMs,
      total_solve_time_ms: totalMs,
      option_switches: switches,
      hint_used: hintUnlocked,
    };
    const res = await submitQuizAnswer(payload, question);
    setSubmitting(false);
    setResult(res);
    onAttempted(payload, res);
  };

  return (
    <View style={styles.card}>
      <View style={styles.topRow}>
        <View style={[styles.badge, isSpeedCheck ? styles.speedBadge : styles.quizBadge]}>
          <Ionicons name={isSpeedCheck ? 'timer' : 'help-circle'} size={14} color={colors.bg} />
          <Text style={styles.badgeText}>
            {isSpeedCheck ? `FSRS SPEED CHECK (${fsrsIntervalDays ?? 3}d)` : question.archetype}
          </Text>
        </View>
        <View style={[styles.timerPill, { borderColor: timerColor }]}>
          <Ionicons name="stopwatch-outline" size={14} color={timerColor} />
          <Text style={[styles.timerText, { color: timerColor }]}>{remaining}s</Text>
        </View>
      </View>

      <View style={styles.metaRow}>
        <Text style={styles.metaText}>{question.topic_slug.replace(/-/g, ' ')}</Text>
        <Text style={styles.metaText}>Elo {Math.round(question.elo_difficulty)}</Text>
      </View>

      <MathText latex={question.question_latex} style={styles.questionText} />

      <View style={styles.optionsGrid}>
        {(['A', 'B', 'C', 'D'] as const).map((key) => {
          const val = question.options_json[key];
          if (!val) return null;
          const isSelected = selected === key;
          const isCorrect = result && result.correct_option === key;
          const isWrongSelection = result && isSelected && !result.is_correct;

          return (
            <TouchableOpacity
              key={key}
              style={[
                styles.optionBtn,
                isSelected && styles.optionSelected,
                isCorrect && styles.optionCorrect,
                isWrongSelection && styles.optionWrong,
              ]}
              onPress={() => handleSelect(key)}
              activeOpacity={0.8}
              disabled={Boolean(result)}
            >
              <Text style={styles.optionKey}>{key}</Text>
              <MathText latex={val} style={styles.optionVal} />
            </TouchableOpacity>
          );
        })}
      </View>

      {!result ? (
        <View style={styles.actionsRow}>
          <TouchableOpacity
            style={styles.hintBtn}
            onPress={handleUnlockHint}
            disabled={hintUnlocked || loadingHint}
          >
            <Ionicons name="bulb-outline" size={16} color={colors.accent} />
            <Text style={styles.hintBtnText}>
              {hintUnlocked ? 'Hint Active' : loadingHint ? 'Loading...' : 'Hint (Rewarded)'}
            </Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.submitBtn, !selected && styles.submitDisabled]}
            onPress={handleSubmit}
            disabled={!selected || submitting}
          >
            <Text style={styles.submitBtnText}>{submitting ? 'Checking...' : 'Check Answer'}</Text>
          </TouchableOpacity>
        </View>
      ) : null}

      {hintUnlocked && !result ? (
        <View style={styles.hintBox}>
          <Text style={styles.hintTitle}>Shortcut Hint</Text>
          <MathText latex={question.shortcut_latex ?? 'Look for a clean base or cycle pattern.'} style={styles.hintBody} />
        </View>
      ) : null}

      {result ? (
        <View style={[styles.resultBox, result.is_correct ? styles.resultCorrect : styles.resultWrong]}>
          <Text style={[styles.resultTitle, { color: result.is_correct ? colors.success : colors.danger }]}>
            {result.is_correct ? 'Correct!' : `Incorrect · Answer: ${result.correct_option}`}
          </Text>
          <Text style={styles.resultMeta}>
            Elo {result.user_elo_before} → {result.user_elo_after} · Speed Ratio {result.speed_ratio}x · S={result.actual_score}
          </Text>
          <MathText latex={result.solution_latex} style={styles.resultBody} />
          <View style={styles.shortcutPill}>
            <Text style={styles.shortcutLabel}>10s Shortcut: </Text>
            <MathText latex={result.shortcut_latex} style={styles.shortcutText} />
          </View>
        </View>
      ) : null}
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
  topRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  badge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: radius.pill,
  },
  quizBadge: { backgroundColor: colors.purple },
  speedBadge: { backgroundColor: colors.success },
  badgeText: { color: colors.bg, fontSize: 11, fontWeight: '800' },
  timerPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    borderWidth: 1,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: radius.pill,
  },
  timerText: { fontSize: 13, fontWeight: '800' },
  metaRow: { flexDirection: 'row', justifyContent: 'space-between' },
  metaText: { color: colors.textMuted, fontSize: 12, textTransform: 'capitalize' },
  questionText: { fontSize: 18, fontWeight: '700', lineHeight: 26, color: colors.text },
  optionsGrid: { gap: spacing.sm },
  optionBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    backgroundColor: colors.surfaceElevated,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.md,
    padding: spacing.md,
  },
  optionSelected: { borderColor: colors.primary, backgroundColor: 'rgba(56,189,248,0.14)' },
  optionCorrect: { borderColor: colors.success, backgroundColor: colors.successBg },
  optionWrong: { borderColor: colors.danger, backgroundColor: colors.dangerBg },
  optionKey: { color: colors.primary, fontWeight: '800', fontSize: 15, width: 20 },
  optionVal: { fontSize: 16, fontWeight: '600', flex: 1 },
  actionsRow: { flexDirection: 'row', gap: spacing.sm },
  hintBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: spacing.md,
    paddingVertical: 12,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.accent,
  },
  hintBtnText: { color: colors.accent, fontWeight: '700', fontSize: 13 },
  submitBtn: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.primary,
    borderRadius: radius.md,
    paddingVertical: 12,
  },
  submitDisabled: { opacity: 0.45 },
  submitBtnText: { color: colors.bg, fontWeight: '800', fontSize: 15 },
  hintBox: {
    backgroundColor: colors.warningBg,
    borderRadius: radius.md,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.warning,
  },
  hintTitle: { color: colors.accent, fontSize: 12, fontWeight: '800', marginBottom: 4 },
  hintBody: { fontSize: 14, color: colors.text },
  resultBox: {
    borderRadius: radius.md,
    padding: spacing.md,
    borderWidth: 1,
    gap: 6,
  },
  resultCorrect: { backgroundColor: colors.successBg, borderColor: colors.success },
  resultWrong: { backgroundColor: colors.dangerBg, borderColor: colors.danger },
  resultTitle: { fontSize: 16, fontWeight: '800' },
  resultMeta: { color: colors.textMuted, fontSize: 12, fontWeight: '600' },
  resultBody: { fontSize: 14, lineHeight: 20, color: colors.text },
  shortcutPill: {
    backgroundColor: 'rgba(11,18,32,0.55)',
    borderRadius: radius.sm,
    padding: spacing.sm,
    flexDirection: 'row',
    flexWrap: 'wrap',
  },
  shortcutLabel: { color: colors.accent, fontWeight: '800', fontSize: 13 },
  shortcutText: { color: colors.text, fontSize: 13, fontWeight: '600' },
});
