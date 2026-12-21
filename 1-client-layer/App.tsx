import React, { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { OFFLINE_DAILY_FEED, OFFLINE_ROADMAP } from './src/data/fallbackData';
import { DailyFeedScreen } from './src/screens/DailyFeedScreen';
import { RoadmapScreen } from './src/screens/RoadmapScreen';
import { getDailyFeed, getRoadmap } from './src/services/api';
import {
  cacheDailyMix,
  getQueuedTelemetryCount,
  readCachedDailyMix,
  syncTelemetryNow,
} from './src/services/syncQueue';
import { colors, radius, spacing } from './src/theme/tokens';
import { DailyFeedResponse, RoadmapResponse } from './src/types/models';

const USER_ID = 'usr_demo';
type Tab = 'FEED' | 'ROADMAP';

export default function App() {
  const [tab, setTab] = useState<Tab>('FEED');
  const [roadmap, setRoadmap] = useState<RoadmapResponse>(OFFLINE_ROADMAP);
  const [feed, setFeed] = useState<DailyFeedResponse>(OFFLINE_DAILY_FEED);
  const [isOffline, setIsOffline] = useState(true);
  const [elo, setElo] = useState(1000);
  const [queuedCount, setQueuedCount] = useState(0);

  const loadData = useCallback(async () => {
    const cached = readCachedDailyMix();
    if (cached) setFeed(cached);

    const [rmRes, feedRes] = await Promise.all([getRoadmap(USER_ID), getDailyFeed(USER_ID)]);
    setRoadmap(rmRes.data);
    setFeed(feedRes.data);
    setIsOffline(rmRes.offline || feedRes.offline);
    cacheDailyMix(feedRes.data);

    const activeNode = rmRes.data.topics.find((t) => t.slug === rmRes.data.active_topic_slug);
    if (activeNode) setElo(Math.round(activeNode.elo_rating));
    setQueuedCount(getQueuedTelemetryCount());
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSyncPress = async () => {
    const res = await syncTelemetryNow();
    setQueuedCount(res.remaining);
  };

  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.safe} edges={['top', 'bottom']}>
        <StatusBar style="light" />

        <View style={styles.header}>
          <View>
            <Text style={styles.brand}>MathsAI</Text>
            <Text style={styles.subtitle}>Competitive Math Engine</Text>
          </View>
          <View style={styles.headerPills}>
            <View style={styles.eloPill}>
              <Ionicons name="trending-up" size={14} color={colors.accent} />
              <Text style={styles.eloText}>{elo} Elo</Text>
            </View>
            <TouchableOpacity style={styles.syncPill} onPress={handleSyncPress}>
              <Ionicons name="cloud-upload-outline" size={14} color={colors.primary} />
              <Text style={styles.syncText}>{queuedCount}</Text>
            </TouchableOpacity>
          </View>
        </View>

        <View style={styles.body}>
          {tab === 'FEED' ? (
            <DailyFeedScreen
              feed={feed}
              userId={USER_ID}
              onTelemetryQueued={() => setQueuedCount(getQueuedTelemetryCount())}
              onEloUpdated={(newElo) => setElo(Math.round(newElo))}
            />
          ) : (
            <RoadmapScreen
              roadmap={roadmap}
              isOffline={isOffline}
              onSelectTopic={() => setTab('FEED')}
            />
          )}
        </View>

        <View style={styles.tabBar}>
          <TouchableOpacity
            style={[styles.tabBtn, tab === 'FEED' && styles.tabBtnActive]}
            onPress={() => setTab('FEED')}
          >
            <Ionicons
              name={tab === 'FEED' ? 'flame' : 'flame-outline'}
              size={22}
              color={tab === 'FEED' ? colors.primary : colors.textMuted}
            />
            <Text style={[styles.tabLabel, tab === 'FEED' && styles.tabLabelActive]}>
              Daily AI Feed
            </Text>
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.tabBtn, tab === 'ROADMAP' && styles.tabBtnActive]}
            onPress={() => setTab('ROADMAP')}
          >
            <Ionicons
              name={tab === 'ROADMAP' ? 'git-network' : 'git-network-outline'}
              size={22}
              color={tab === 'ROADMAP' ? colors.primary : colors.textMuted}
            />
            <Text style={[styles.tabLabel, tab === 'ROADMAP' && styles.tabLabelActive]}>
              Roadmap DAG
            </Text>
          </TouchableOpacity>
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
  },
  brand: { color: colors.text, fontSize: 20, fontWeight: '900', letterSpacing: 0.3 },
  subtitle: { color: colors.textMuted, fontSize: 11, fontWeight: '600' },
  headerPills: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  eloPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    paddingHorizontal: 10,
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
    paddingVertical: 5,
    borderRadius: radius.pill,
  },
  syncText: { color: colors.primary, fontWeight: '800', fontSize: 12 },
  body: { flex: 1 },
  tabBar: {
    flexDirection: 'row',
    backgroundColor: colors.surface,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.lg,
    gap: spacing.md,
  },
  tabBtn: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
    paddingVertical: 6,
    borderRadius: radius.md,
  },
  tabBtnActive: { backgroundColor: colors.surfaceElevated },
  tabLabel: { color: colors.textMuted, fontSize: 11, fontWeight: '700' },
  tabLabelActive: { color: colors.primary },
});
