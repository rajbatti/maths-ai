import React, { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { OFFLINE_DAILY_FEED, OFFLINE_ROADMAP } from './src/data/fallbackData';
import { DailyFeedScreen } from './src/screens/DailyFeedScreen';
import { LoginScreen } from './src/screens/LoginScreen';
import { RoadmapScreen } from './src/screens/RoadmapScreen';
import { getDailyFeed, getRoadmap } from './src/services/api';
import { AuthSession, clearSession, loadSession } from './src/services/auth';
import {
  cacheDailyMix,
  getQueuedTelemetryCount,
  readCachedDailyMix,
  syncTelemetryNow,
} from './src/services/syncQueue';
import { colors, radius, shadows, spacing } from './src/theme/tokens';
import { DailyFeedResponse, RoadmapResponse } from './src/types/models';

type Tab = 'FEED' | 'ROADMAP';

export default function App() {
  const [authReady, setAuthReady] = useState(false);
  const [session, setSession] = useState<AuthSession | null>(null);
  const [tab, setTab] = useState<Tab>('FEED');
  const [roadmap, setRoadmap] = useState<RoadmapResponse>(OFFLINE_ROADMAP);
  const [feed, setFeed] = useState<DailyFeedResponse>(OFFLINE_DAILY_FEED);
  const [isOffline, setIsOffline] = useState(true);
  const [elo, setElo] = useState(1000);
  const [streak, setStreak] = useState(7);
  const [queuedCount, setQueuedCount] = useState(0);
  const [syncLabel, setSyncLabel] = useState<string | null>(null);

  const userId = session?.user_id ?? 'usr_demo';

  useEffect(() => {
    loadSession().then((saved) => {
      if (saved) setSession(saved);
      setAuthReady(true);
    });
  }, []);

  const loadData = useCallback(async () => {
    if (!session) return;
    const cached = readCachedDailyMix();
    if (cached) setFeed(cached);

    const [rmRes, feedRes] = await Promise.all([getRoadmap(session.user_id), getDailyFeed(session.user_id)]);
    setRoadmap(rmRes.data);
    setFeed(feedRes.data);
    setIsOffline(rmRes.offline || feedRes.offline);
    cacheDailyMix(feedRes.data);

    const activeNode = rmRes.data.topics.find((t) => t.slug === rmRes.data.active_topic_slug);
    if (activeNode) setElo(Math.round(activeNode.elo_rating));
    setQueuedCount(getQueuedTelemetryCount());
  }, [session]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSyncPress = async () => {
    const res = await syncTelemetryNow();
    setQueuedCount(res.remaining);
    setSyncLabel(res.flushed > 0 ? `Synced ${res.flushed}` : 'All synced');
    setTimeout(() => setSyncLabel(null), 1800);
  };

  const handleSignOut = async () => {
    await clearSession();
    setSession(null);
  };

  if (!authReady) {
    return (
      <SafeAreaProvider>
        <SafeAreaView style={styles.safe} edges={['top', 'bottom']}>
          <StatusBar style="light" />
        </SafeAreaView>
      </SafeAreaProvider>
    );
  }

  if (!session) {
    return (
      <SafeAreaProvider>
        <SafeAreaView style={styles.safe} edges={['top', 'bottom']}>
          <StatusBar style="light" />
          <LoginScreen onSignedIn={setSession} />
        </SafeAreaView>
      </SafeAreaProvider>
    );
  }

  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.safe} edges={['top', 'bottom']}>
        <StatusBar style="light" />

        {/* Stylish top header with brand mark & live gamified pills */}
        <View style={styles.header}>
          <View style={styles.brandRow}>
            <View style={styles.logoBadge}>
              <Ionicons name="infinite" size={20} color={colors.bg} />
            </View>
            <View>
              <View style={styles.brandTitleRow}>
                <Text style={styles.brand}>MathsAI</Text>
                <View style={[styles.liveDot, isOffline ? styles.dotOffline : styles.dotLive]} />
              </View>
              <Text style={styles.subtitle}>
                {syncLabel ?? (isOffline ? 'Offline Mode · Cached' : 'Live Adaptive Engine')}
              </Text>
            </View>
          </View>

          <View style={styles.statsRow}>
            <View style={styles.streakPill}>
              <Ionicons name="flame" size={14} color={colors.warning} />
              <Text style={styles.streakText}>{streak}d</Text>
            </View>
            <View style={styles.eloPill}>
              <Ionicons name="flash" size={13} color={colors.accent} />
              <Text style={styles.eloText}>{elo}</Text>
            </View>
            <TouchableOpacity style={styles.syncPill} onPress={handleSyncPress} activeOpacity={0.8}>
              <Ionicons
                name={queuedCount > 0 ? 'cloud-upload' : 'cloud-done-outline'}
                size={15}
                color={queuedCount > 0 ? colors.primary : colors.textMuted}
              />
              {queuedCount > 0 ? <Text style={styles.syncCount}>{queuedCount}</Text> : null}
            </TouchableOpacity>
            <TouchableOpacity style={styles.syncPill} onPress={handleSignOut} activeOpacity={0.8}>
              <Ionicons name="log-out-outline" size={15} color={colors.textMuted} />
            </TouchableOpacity>
          </View>
        </View>

        <View style={styles.body}>
          {tab === 'FEED' ? (
            <DailyFeedScreen
              feed={feed}
              userId={userId}
              onTelemetryQueued={() => setQueuedCount(getQueuedTelemetryCount())}
              onEloUpdated={(newElo) => {
                setElo(Math.round(newElo));
                setStreak((s) => s);
              }}
            />
          ) : (
            <RoadmapScreen
              roadmap={roadmap}
              isOffline={isOffline}
              onSelectTopic={() => setTab('FEED')}
            />
          )}
        </View>

        {/* Floating pill-style bottom navigation bar */}
        <View style={styles.tabBarWrap}>
          <View style={styles.tabBar}>
            <TouchableOpacity
              style={[styles.tabBtn, tab === 'FEED' && styles.tabBtnActive]}
              onPress={() => setTab('FEED')}
              activeOpacity={0.85}
            >
              <Ionicons
                name={tab === 'FEED' ? 'sparkles' : 'sparkles-outline'}
                size={19}
                color={tab === 'FEED' ? colors.bg : colors.textMuted}
              />
              <Text style={[styles.tabLabel, tab === 'FEED' && styles.tabLabelActive]}>
                Daily Feed
              </Text>
            </TouchableOpacity>

            <TouchableOpacity
              style={[styles.tabBtn, tab === 'ROADMAP' && styles.tabBtnActive]}
              onPress={() => setTab('ROADMAP')}
              activeOpacity={0.85}
            >
              <Ionicons
                name={tab === 'ROADMAP' ? 'git-network' : 'git-network-outline'}
                size={19}
                color={tab === 'ROADMAP' ? colors.bg : colors.textMuted}
              />
              <Text style={[styles.tabLabel, tab === 'ROADMAP' && styles.tabLabelActive]}>
                Roadmap
              </Text>
            </TouchableOpacity>
          </View>
        </View>
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.bg },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
    backgroundColor: colors.bgAlt,
  },
  brandRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  logoBadge: {
    width: 36,
    height: 36,
    borderRadius: 12,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
    ...shadows.glowCyan,
  },
  brandTitleRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  brand: { color: colors.text, fontSize: 19, fontWeight: '900', letterSpacing: 0.2 },
  liveDot: { width: 7, height: 7, borderRadius: 4 },
  dotLive: { backgroundColor: colors.success },
  dotOffline: { backgroundColor: colors.warning },
  subtitle: { color: colors.textMuted, fontSize: 11, fontWeight: '600', marginTop: 1 },
  statsRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  streakPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 3,
    backgroundColor: colors.warningSoft,
    borderColor: 'rgba(251,146,60,0.35)',
    borderWidth: 1,
    paddingHorizontal: 9,
    paddingVertical: 5,
    borderRadius: radius.pill,
  },
  streakText: { color: colors.warning, fontWeight: '800', fontSize: 12 },
  eloPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 3,
    backgroundColor: colors.accentSoft,
    borderColor: 'rgba(251,191,36,0.35)',
    borderWidth: 1,
    paddingHorizontal: 9,
    paddingVertical: 5,
    borderRadius: radius.pill,
  },
  eloText: { color: colors.accent, fontWeight: '800', fontSize: 12 },
  syncPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    paddingHorizontal: 9,
    paddingVertical: 6,
    borderRadius: radius.pill,
  },
  syncCount: { color: colors.primary, fontWeight: '800', fontSize: 11 },
  body: { flex: 1 },
  tabBarWrap: {
    paddingHorizontal: spacing.xl,
    paddingTop: spacing.sm,
    paddingBottom: spacing.sm,
    backgroundColor: colors.bg,
  },
  tabBar: {
    flexDirection: 'row',
    backgroundColor: colors.surface,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    padding: 4,
    gap: 4,
    ...shadows.card,
  },
  tabBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 7,
    paddingVertical: 11,
    borderRadius: radius.pill,
  },
  tabBtnActive: {
    backgroundColor: colors.primary,
    ...shadows.glowCyan,
  },
  tabLabel: { color: colors.textMuted, fontSize: 13, fontWeight: '800', letterSpacing: 0.2 },
  tabLabelActive: { color: colors.bg },
});
