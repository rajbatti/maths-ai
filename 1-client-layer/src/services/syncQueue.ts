/**
 * Offline-First Sync Queue (Technical Design Document Section 2.1).
 * Caches the Daily Mix locally in SQLite (with safe in-memory fallback on Web)
 * and batch-flushes telemetry events when connectivity returns.
 */

import { Platform } from 'react-native';
import { DailyFeedResponse, TelemetryEvent } from '../types/models';
import { flushTelemetryBatch } from './api';

type SQLiteDb = {
  execSync: (sql: string) => void;
  runSync: (sql: string, params?: (string | number)[]) => void;
  getAllSync: <T>(sql: string) => T[];
};

let memoryQueue: TelemetryEvent[] = [];
let memoryCachedFeed: DailyFeedResponse | null = null;
let dbInstance: SQLiteDb | null = null;

function getDb(): SQLiteDb | null {
  if (Platform.OS === 'web') return null;
  if (dbInstance) return dbInstance;
  try {
    // eslint-disable-next-line @typescript-eslint/no-var-requires
    const SQLite = require('expo-sqlite') as { openDatabaseSync: (name: string) => SQLiteDb };
    const db = SQLite.openDatabaseSync('mathsai_offline.db');
    db.execSync(
      'CREATE TABLE IF NOT EXISTS telemetry_queue (event_id TEXT PRIMARY KEY, payload TEXT NOT NULL);'
    );
    db.execSync(
      'CREATE TABLE IF NOT EXISTS daily_mix_cache (cache_key TEXT PRIMARY KEY, payload TEXT NOT NULL);'
    );
    dbInstance = db;
    return db;
  } catch {
    return null;
  }
}

export function enqueueTelemetry(event: TelemetryEvent): void {
  const db = getDb();
  if (db) {
    db.runSync(
      'INSERT OR REPLACE INTO telemetry_queue (event_id, payload) VALUES (?, ?);',
      [event.event_id, JSON.stringify(event)]
    );
    return;
  }
  memoryQueue.push(event);
}

export function getQueuedTelemetryCount(): number {
  const db = getDb();
  if (db) {
    const rows = db.getAllSync<{ cnt: number }>('SELECT COUNT(*) as cnt FROM telemetry_queue;');
    return rows[0]?.cnt ?? 0;
  }
  return memoryQueue.length;
}

export async function syncTelemetryNow(): Promise<{ flushed: number; remaining: number }> {
  const db = getDb();
  if (db) {
    const rows = db.getAllSync<{ event_id: string; payload: string }>(
      'SELECT event_id, payload FROM telemetry_queue LIMIT 50;'
    );
    if (!rows.length) return { flushed: 0, remaining: 0 };
    const events = rows.map((r) => JSON.parse(r.payload) as TelemetryEvent);
    const ok = await flushTelemetryBatch(events);
    if (ok) {
      for (const r of rows) {
        db.runSync('DELETE FROM telemetry_queue WHERE event_id = ?;', [r.event_id]);
      }
      return { flushed: events.length, remaining: getQueuedTelemetryCount() };
    }
    return { flushed: 0, remaining: getQueuedTelemetryCount() };
  }

  if (!memoryQueue.length) return { flushed: 0, remaining: 0 };
  const batch = memoryQueue.slice(0, 50);
  const ok = await flushTelemetryBatch(batch);
  if (ok) {
    memoryQueue = memoryQueue.slice(batch.length);
    return { flushed: batch.length, remaining: memoryQueue.length };
  }
  return { flushed: 0, remaining: memoryQueue.length };
}

export function cacheDailyMix(feed: DailyFeedResponse): void {
  const db = getDb();
  if (db) {
    db.runSync(
      'INSERT OR REPLACE INTO daily_mix_cache (cache_key, payload) VALUES (?, ?);',
      ['latest', JSON.stringify(feed)]
    );
    return;
  }
  memoryCachedFeed = feed;
}

export function readCachedDailyMix(): DailyFeedResponse | null {
  const db = getDb();
  if (db) {
    const rows = db.getAllSync<{ payload: string }>(
      "SELECT payload FROM daily_mix_cache WHERE cache_key = 'latest';"
    );
    return rows[0] ? (JSON.parse(rows[0].payload) as DailyFeedResponse) : null;
  }
  return memoryCachedFeed;
}
