# Competitive Math AI Learning Platform

End-to-end implementation of the **Competitive Math AI Learning Platform** Technical Design Document (v1.0), organized into four decoupled system folders:

| System Folder | Plane | Responsibility | Primary Tech Stack |
|---|---|---|---|
| [`1-client-layer/`](./1-client-layer) | **System 1: Client Layer** | Sequential Roadmap UI, Vertical 1-min HLS Video Feed, KaTeX Timed Quiz Runner, Offline-First Sync Queue, Rewarded/Native Ad Layer | React Native (**Expo**), TypeScript, `expo-sqlite`, `expo-video`, KaTeX WebView renderer |
| [`2-api-adaptive-engine/`](./2-api-adaptive-engine) | **System 2: Real-Time API & Adaptive Engine** | Sequential DAG Roadmap, Dual-Axis User State Machine, Speed-Weighted Elo rating, ZPD question selector, Telemetry ingestion | FastAPI (Python), PostgreSQL (`pgvector`), Redis (with in-memory dev fallback) |
| [`3-ai-content-factory/`](./3-ai-content-factory) | **System 3: Background AI Content Factory** | 5-stage Zero-Hallucination Question Pipeline (LLM + sandboxed SymPy + cosine dedup) & 6-step Manim 9:16 Video Pipeline (Script + Edge-TTS + Manim + FFmpeg HLS + R2) | Python, SymPy, Docker sandbox, Manim CE, Edge-TTS, FFmpeg, Cloudflare R2 / GCS |
| [`4-analytics-engine/`](./4-analytics-engine) | **System 4: Self-Learning Analytics Engine** | Redis Streams telemetry consumer, Loop 1 Per-User Daily Mix Ranker (40/30/20/10 + FSRS), Loop 2 Overnight Cohort Self-Learning (Elo recalibration, video pruning, DAG weights) | Python, Redis Streams, FSRS, ClickHouse/BigQuery adapter |

## Daily Automated Execution Timeline (IST)

| Time | System | Job |
|---|---|---|
| **02:00 AM** | `4-analytics-engine` | Loop 2 Cohort Analytics: recalibrate question Elo, score/prune videos, update DAG prerequisite weights |
| **03:00 AM** | `3-ai-content-factory` | AI Question Factory: gap analysis -> LLM JSON -> SymPy sandbox -> semantic dedup -> publish |
| **03:30 AM** | `3-ai-content-factory` | AI Video Factory: priority queue -> 125–140w script -> Edge-TTS -> Manim 9:16 -> FFmpeg HLS -> R2 |
| **05:00 AM** | `4-analytics-engine` | Loop 1 Feed Pre-Computation: build 40/30/20/10 Daily Mix per active user in Redis |
| **24/7** | `2-api-adaptive-engine` + `1-client-layer` | Serve roadmap & feed (<100ms), update speed-weighted Elo, stream telemetry, enforce Zero-Friction ads |

## Quick Start

### 1. Infrastructure (Optional for Postgres + Redis)
```bash
docker compose up -d postgres redis
```
> Both `2-api-adaptive-engine` and `4-analytics-engine` include a zero-dependency in-memory dev fallback so you can run API servers, pipelines, and tests immediately without Docker.

### 2. Real-Time API & Adaptive Engine (`2-api-adaptive-engine`)
```bash
cd 2-api-adaptive-engine
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Background AI Content Factory (`3-ai-content-factory`)
```bash
cd 3-ai-content-factory
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 -m jobs.run_factory --job all --dry-run
```

### 4. Self-Learning Analytics Engine (`4-analytics-engine`)
```bash
cd 4-analytics-engine
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 -m jobs.run_analytics --job all
```

### 5. React Native (Expo) Client App (`1-client-layer`)
```bash
cd 1-client-layer
npm install
npx expo start
```
