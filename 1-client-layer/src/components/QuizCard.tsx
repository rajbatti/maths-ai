import React, { useEffect, useRef, useState } from 'react';
import { Animated, ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { showRewardedVideo } from '../services/ads';
import { submitQuizAnswer } from '../services/api';
import { QuestionItem, SubmitQuizPayload, SubmitQuizResult } from '../types/models';
import { colors, radius, shadows, spacing } from '../theme/tokens';
import { MathText } from './MathText';

interface QuizCardProps {
  question: QuestionItem;
  userId: string;
  isSpeedCheck?: boolean;
  fsrsIntervalDays?: number;
  fullScreen?: boolean;
  isActive?: boolean;
  onAttempted: (payload: SubmitQuizPayload, result: SubmitQuizResult) => void;
}

export function QuizCard({
  question,
  userId,
  isSpeedCheck = false,
  fsrsIntervalDays,
  fullScreen = false,
  isActive = true,
  onAttempted,
}: QuizCardProps) {
  const activeMsRef = useRef<number>(0);
  const lastTickRef = useRef<number | null>(null);
  const firstTapMsRef = useRef<number | null>(null);
  const scaleAnim = useRef(new Animated.Value(1)).current;
  const [selected, setSelected] = useState<'A' | 'B' | 'C' | 'D' | null>(null);
  const [switches, setSwitches] = useState(0);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [hintUnlocked, setHintUnlocked] = useState(false);
  const [loadingHint, setLoadingHint] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<SubmitQuizResult | null>(null);

  // Only tick countdown timer when this reel page is actively visible on screen
  useEffect(() => {
    if (result || !isActive) {
      lastTickRef.current = null;
      return;
    }
    lastTickRef.current = Date.now();
    const id = setInterval(() => {
      const now = Date.now();
      if (lastTickRef.current !== null) {
        activeMsRef.current += now - lastTickRef.current;
      }
      lastTickRef.current = now;
      setElapsedSec(activeMsRef.current / 1000);
    }, 150);
    return () => {
      if (lastTickRef.current !== null) {
        activeMsRef.current += Date.now() - lastTickRef.current;
        lastTickRef.current = null;
      }
      clearInterval(id);
    };
  }, [result, isActive]);

  const targetSec = Math.max(question.target_time_sec || 45, 1);
  const remaining = Math.max(0, Math.ceil(targetSec - elapsedSec));
  const timeFrac = Math.max(0, Math.min(1, (targetSec - elapsedSec) / targetSec));
  const timerColor = remaining <= 10 ? colors.danger : remaining <= 20 ? colors.accent : colors.success;

  const handleSelect = (opt: 'A' | 'B' | 'C' | 'D') => {
    if (result) return;
    if (firstTapMsRef.current === null) {
      firstTapMsRef.current = Math.max(1, activeMsRef.current);
    }
    if (selected !== null && selected !== opt) {
      setSwitches((s) => s + 1);
    }
    setSelected(opt);
    Animated.sequence([
      Animated.timing(scaleAnim, { toValue: 0.985, duration: 60, useNativeDriver: true }),
      Animated.spring(scaleAnim, { toValue: 1, friction: 5, useNativeDriver: true }),
    ]).start();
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
    const totalMs = Math.max(1, activeMsRef.current);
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

  const speedLabel = result
    ? result.speed_ratio <= 0.75
      ? 'BLITZ'
      : result.speed_ratio <= 1.0
      ? 'ON PACE'
      : 'STEADY'
    : null;
  const eloDelta = result ? Math.round((result.user_elo_after - result.user_elo_before) * 10) / 10 : 0;

  return (
    <Animated.View style={[styles.card, fullScreen && styles.cardFull, { transform: [{ scale: scaleAnim }] }]}>
      {/* Live urgency countdown strip along top edge */}
      <View style={styles.countdownTrack}>
        <View
          style={[
            styles.countdownFill,
            { width: `${timeFrac * 100}%`, backgroundColor: result ? colors.borderStrong : timerColor },
          ]}
        />
      </View>

      <ScrollView
        contentContainerStyle={[styles.body, fullScreen && styles.bodyFull]}
        showsVerticalScrollIndicator={false}
        bounces={false}
      >
        <View style={styles.topRow}>
          <View style={[styles.badge, isSpeedCheck ? styles.speedBadge : styles.quizBadge]}>
            <Ionicons name={isSpeedCheck ? 'timer' : 'flash'} size={12} color={colors.bg} />
            <Text style={styles.badgeText}>
              {isSpeedCheck ? `FSRS REVIEW · ${fsrsIntervalDays ?? 3}D` : question.archetype}
            </Text>
          </View>
          <View style={[styles.timerPill, { borderColor: timerColor, backgroundColor: `${timerColor}18` }]}>
            <Ionicons name="stopwatch-outline" size={13} color={timerColor} />
            <Text style={[styles.timerText, { color: timerColor }]}>{remaining}s</Text>
          </View>
        </View>

        <View style={styles.metaRow}>
          <View style={styles.metaChip}>
            <Text style={styles.metaText}>{question.topic_slug.replace(/-/g, ' ')}</Text>
          </View>
          <View style={styles.metaChip}>
            <Ionicons name="bar-chart-outline" size={11} color={colors.accent} />
            <Text style={styles.metaElo}>Elo {Math.round(question.elo_difficulty)}</Text>
          </View>
        </View>

        <MathText latex={question.question_latex} style={styles.questionText} />

        <View style={styles.optionsGrid}>
          {(['A', 'B', 'C', 'D'] as const).map((key) => {
            const val = question.options_json[key];
            if (!val) return null;
            const isSelected = selected === key;
            const isCorrect = Boolean(result && result.correct_option === key);
            const isWrongSelection = Boolean(result && isSelected && !result.is_correct);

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
                activeOpacity={0.82}
                disabled={Boolean(result)}
              >
                <View
                  style={[
                    styles.keyCircle,
                    isSelected && styles.keyCircleSelected,
                    isCorrect && styles.keyCircleCorrect,
                    isWrongSelection && styles.keyCircleWrong,
                  ]}
                >
                  <Text
                    style={[
                      styles.optionKey,
                      (isSelected || isCorrect || isWrongSelection) && { color: colors.bg },
                    ]}
                  >
                    {key}
                  </Text>
                </View>
                <MathText latex={val} style={styles.optionVal} />
                {isCorrect ? <Ionicons name="checkmark-circle" size={20} color={colors.success} /> : null}
                {isWrongSelection ? <Ionicons name="close-circle" size={20} color={colors.danger} /> : null}
              </TouchableOpacity>
            );
          })}
        </View>

        {!result ? (
          <View style={styles.actionsRow}>
            <TouchableOpacity
              style={[styles.hintBtn, hintUnlocked && styles.hintBtnActive]}
              onPress={handleUnlockHint}
              disabled={hintUnlocked || loadingHint}
              activeOpacity={0.85}
            >
              <Ionicons name="bulb" size={15} color={colors.accent} />
              <Text style={styles.hintBtnText}>
                {hintUnlocked ? 'Hint On' : loadingHint ? '...' : 'Hint'}
              </Text>
            </TouchableOpacity>
            <TouchableOpacity
              style={[styles.submitBtn, !selected && styles.submitDisabled]}
              onPress={handleSubmit}
              disabled={!selected || submitting}
              activeOpacity={0.85}
            >
              <Text style={styles.submitBtnText}>{submitting ? 'Checking...' : 'Check Answer'}</Text>
              <Ionicons name="arrow-forward" size={16} color={colors.bg} />
            </TouchableOpacity>
          </View>
        ) : null}

        {hintUnlocked && !result ? (
          <View style={styles.hintBox}>
            <Text style={styles.hintTitle}>SHORTCUT HINT</Text>
            <MathText
              latex={question.shortcut_latex ?? 'Look for a clean base or cycle pattern.'}
              style={styles.hintBody}
            />
          </View>
        ) : null}

        {result ? (
          <View style={[styles.resultBox, result.is_correct ? styles.resultCorrect : styles.resultWrong]}>
            <View style={styles.resultTopRow}>
              <Text style={[styles.resultTitle, { color: result.is_correct ? colors.success : colors.danger }]}>
                {result.is_correct ? 'Nailed it!' : `Answer: ${result.correct_option}`}
              </Text>
              <View style={styles.deltaRow}>
                {speedLabel ? (
                  <View style={styles.speedPill}>
                    <Text style={styles.speedPillText}>{speedLabel}</Text>
                  </View>
                ) : null}
                <View style={styles.eloDeltaPill}>
                  <Text style={[styles.eloDeltaText, { color: eloDelta >= 0 ? colors.success : colors.danger }]}>
                    {eloDelta >= 0 ? `+${eloDelta}` : eloDelta} Elo
                  </Text>
                </View>
              </View>
            </View>
            <MathText latex={result.solution_latex} style={styles.resultBody} />
            <View style={styles.shortcutBox}>
              <View style={styles.shortcutHeader}>
                <Ionicons name="flash" size={13} color={colors.accent} />
                <Text style={styles.shortcutLabel}>10-SECOND EXAM SHORTCUT</Text>
              </View>
              <MathText latex={result.shortcut_latex} style={styles.shortcutText} />
            </View>
          </View>
        ) : null}
      </ScrollView>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.xl,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    overflow: 'hidden',
    ...shadows.card,
  },
  cardFull: {
    flex: 1,
  },
  countdownTrack: {
    height: 5,
    backgroundColor: 'rgba(148,163,184,0.14)',
    width: '100%',
  },
  countdownFill: {
    height: '100%',
  },
  body: {
    padding: spacing.lg,
    gap: spacing.md,
  },
  bodyFull: {
    flexGrow: 1,
    justifyContent: 'center',
    paddingTop: spacing.xl + 16,
  },
  topRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  badge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: radius.pill,
  },
  quizBadge: { backgroundColor: colors.purple },
  speedBadge: { backgroundColor: colors.success },
  badgeText: { color: colors.bg, fontSize: 10, fontWeight: '900', letterSpacing: 0.5 },
  timerPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    borderWidth: 1,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: radius.pill,
  },
  timerText: { fontSize: 12, fontWeight: '900' },
  metaRow: { flexDirection: 'row', gap: 8, alignItems: 'center' },
  metaChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: colors.bgAlt,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: radius.pill,
  },
  metaText: { color: colors.textMuted, fontSize: 11, fontWeight: '700', textTransform: 'capitalize' },
  metaElo: { color: colors.accent, fontSize: 11, fontWeight: '800' },
  questionText: { fontSize: 19, fontWeight: '800', lineHeight: 27, color: colors.text, marginTop: 2 },
  optionsGrid: { gap: spacing.sm },
  optionBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    backgroundColor: colors.surfaceElevated,
    borderWidth: 1.5,
    borderColor: colors.border,
    borderRadius: radius.md,
    paddingVertical: 13,
    paddingHorizontal: 14,
  },
  optionSelected: { borderColor: colors.primary, backgroundColor: colors.primarySoft },
  optionCorrect: { borderColor: colors.success, backgroundColor: colors.successSoft },
  optionWrong: { borderColor: colors.danger, backgroundColor: colors.dangerSoft },
  keyCircle: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: colors.bgAlt,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    alignItems: 'center',
    justifyContent: 'center',
  },
  keyCircleSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  keyCircleCorrect: { backgroundColor: colors.success, borderColor: colors.success },
  keyCircleWrong: { backgroundColor: colors.danger, borderColor: colors.danger },
  optionKey: { color: colors.textSecondary, fontWeight: '900', fontSize: 13 },
  optionVal: { fontSize: 16, fontWeight: '700', flex: 1, color: colors.text },
  actionsRow: { flexDirection: 'row', gap: spacing.sm, marginTop: 2 },
  hintBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 15,
    paddingVertical: 13,
    borderRadius: radius.md,
    backgroundColor: colors.accentSoft,
    borderWidth: 1,
    borderColor: 'rgba(251,191,36,0.45)',
  },
  hintBtnActive: { opacity: 0.65 },
  hintBtnText: { color: colors.accent, fontWeight: '800', fontSize: 13 },
  submitBtn: {
    flex: 1,
    flexDirection: 'row',
    gap: 6,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.primary,
    borderRadius: radius.md,
    paddingVertical: 13,
    ...shadows.glowCyan,
  },
  submitDisabled: { opacity: 0.38 },
  submitBtnText: { color: colors.bg, fontWeight: '900', fontSize: 15 },
  hintBox: {
    backgroundColor: colors.accentSoft,
    borderRadius: radius.md,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: 'rgba(251,191,36,0.4)',
    gap: 4,
  },
  hintTitle: { color: colors.accent, fontSize: 10, fontWeight: '900', letterSpacing: 0.8 },
  hintBody: { fontSize: 14, color: colors.text },
  resultBox: {
    borderRadius: radius.md,
    padding: spacing.md,
    borderWidth: 1,
    gap: spacing.sm,
  },
  resultCorrect: { backgroundColor: colors.successSoft, borderColor: 'rgba(52,211,153,0.45)' },
  resultWrong: { backgroundColor: colors.dangerSoft, borderColor: 'rgba(251,113,133,0.45)' },
  resultTopRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  resultTitle: { fontSize: 17, fontWeight: '900' },
  deltaRow: { flexDirection: 'row', gap: 6 },
  speedPill: {
    backgroundColor: colors.primarySoft,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: radius.pill,
  },
  speedPillText: { color: colors.primary, fontSize: 10, fontWeight: '900', letterSpacing: 0.4 },
  eloDeltaPill: {
    backgroundColor: 'rgba(6,10,19,0.6)',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: radius.pill,
  },
  eloDeltaText: { fontSize: 11, fontWeight: '900' },
  resultBody: { fontSize: 14, lineHeight: 21, color: colors.textSecondary },
  shortcutBox: {
    backgroundColor: 'rgba(6,10,19,0.65)',
    borderRadius: radius.sm,
    padding: spacing.md,
    borderLeftWidth: 3,
    borderLeftColor: colors.accent,
    gap: 4,
  },
  shortcutHeader: { flexDirection: 'row', alignItems: 'center', gap: 5 },
  shortcutLabel: { color: colors.accent, fontWeight: '900', fontSize: 10, letterSpacing: 0.8 },
  shortcutText: { color: colors.text, fontSize: 14, fontWeight: '700' },
});
