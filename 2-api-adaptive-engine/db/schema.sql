-- Competitive Math AI Learning Platform
-- Core PostgreSQL + pgvector Schema (Sections 3.3, 5.2, 6.1, 7.1)

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

-- Section 3.3: Users (Google Sign-In accounts)
CREATE TABLE IF NOT EXISTS users (
    user_id       UUID PRIMARY KEY,
    google_sub    TEXT UNIQUE,
    email         TEXT UNIQUE NOT NULL,
    name          TEXT NOT NULL,
    avatar_url    TEXT,
    created_at    TIMESTAMP NOT NULL DEFAULT NOW(),
    last_login_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Section 3.3: Curriculum Roadmap & Progress (DAG)
CREATE TABLE IF NOT EXISTS topics (
    topic_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug            VARCHAR(100) UNIQUE NOT NULL,
    title           VARCHAR(200) NOT NULL,
    level_tier      INT NOT NULL CHECK (level_tier BETWEEN 1 AND 4), -- 1: Foundation, 2: Arithmetic, 3: Advanced, 4: Pro
    target_time_sec INT NOT NULL DEFAULT 45,                         -- Competitive exam benchmark time
    display_order   INT NOT NULL
);

CREATE TABLE IF NOT EXISTS topic_prerequisites (
    topic_id        UUID NOT NULL REFERENCES topics(topic_id) ON DELETE CASCADE,
    prereq_topic_id UUID NOT NULL REFERENCES topics(topic_id) ON DELETE CASCADE,
    weight          FLOAT NOT NULL DEFAULT 1.0, -- Updated by Cohort Self-Learning Engine (Loop 2)
    PRIMARY KEY (topic_id, prereq_topic_id),
    CHECK (topic_id <> prereq_topic_id)
);

CREATE TABLE IF NOT EXISTS user_topic_state (
    user_id         UUID NOT NULL,
    topic_id        UUID NOT NULL REFERENCES topics(topic_id) ON DELETE CASCADE,
    status          VARCHAR(20) NOT NULL DEFAULT 'LOCKED'
                    CHECK (status IN ('LOCKED', 'IN_PROGRESS', 'MASTERED')),
    elo_rating      FLOAT NOT NULL DEFAULT 1000.0, -- User skill rating for this topic
    avg_speed_ratio FLOAT NOT NULL DEFAULT 1.5,    -- user_time / target_time
    accuracy_ema    FLOAT NOT NULL DEFAULT 0.0,    -- Exponential moving average of accuracy
    attempts_count  INT NOT NULL DEFAULT 0,
    next_review_at  TIMESTAMP,                     -- FSRS spaced repetition timestamp
    fsrs_stability  FLOAT NOT NULL DEFAULT 1.0,
    fsrs_difficulty FLOAT NOT NULL DEFAULT 5.0,
    mastered_at     TIMESTAMP,
    PRIMARY KEY (user_id, topic_id)
);

-- Section 5.2: Verified Question Bank (Zero-Hallucination SymPy-verified)
CREATE TABLE IF NOT EXISTS questions (
    question_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    topic_id        UUID NOT NULL REFERENCES topics(topic_id) ON DELETE CASCADE,
    archetype       VARCHAR(30) NOT NULL
                    CHECK (archetype IN ('FOUNDATION', 'DRILL', 'TRAP', 'HYBRID')),
    question_latex  TEXT NOT NULL,
    options_json    JSONB NOT NULL, -- {"A": "...", "B": "...", "C": "...", "D": "..."}
    correct_option  CHAR(1) NOT NULL CHECK (correct_option IN ('A', 'B', 'C', 'D')),
    solution_latex  TEXT NOT NULL,
    shortcut_latex  TEXT NOT NULL,
    sympy_code      TEXT NOT NULL, -- Audit trail of SymPy verification script
    elo_difficulty  FLOAT NOT NULL DEFAULT 1100.0, -- Continuously recalibrated by Loop 2
    target_time_sec INT NOT NULL DEFAULT 45,
    embedding       VECTOR(1024),                  -- Titan Embed V2 (1024-dim) for cosine deduplication (>0.88 rejected)
    status          VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
                    CHECK (status IN ('ACTIVE', 'FLAGGED', 'RETIRED')),
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_questions_topic_arch_elo
    ON questions (topic_id, archetype, elo_difficulty)
    WHERE status = 'ACTIVE';

-- Cosine similarity index for Stage 4 deduplication
CREATE INDEX IF NOT EXISTS idx_questions_embedding_hnsw
    ON questions USING hnsw (embedding vector_cosine_ops);

-- Section 6.1: 1-Minute Manim Micro-Videos
CREATE TABLE IF NOT EXISTS videos (
    video_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    topic_id         UUID NOT NULL REFERENCES topics(topic_id) ON DELETE CASCADE,
    slot_number      INT NOT NULL CHECK (slot_number BETWEEN 1 AND 4),
    -- 1: Core Concept, 2: Formula & Shortcut, 3: Solved Example Foundation, 4: Solved Example Tricky/Trap
    title            VARCHAR(200) NOT NULL,
    hls_url          TEXT NOT NULL,
    captions_url     TEXT,
    duration_sec     FLOAT NOT NULL DEFAULT 55.0,
    script_text      TEXT NOT NULL,
    effectiveness    FLOAT NOT NULL DEFAULT 0.75, -- 0.4 * watch_rate + 0.6 * post_quiz_pass_rate
    watch_completion FLOAT NOT NULL DEFAULT 0.0,
    post_quiz_pass   FLOAT NOT NULL DEFAULT 0.0,
    status           VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
                     CHECK (status IN ('ACTIVE', 'DEPRECATED', 'QUEUED')),
    created_at       TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Section 7.1: Telemetry Audit Table (mirrored from Redis Streams -> BigQuery/ClickHouse)
CREATE TABLE IF NOT EXISTS telemetry_events (
    event_id        VARCHAR(100) PRIMARY KEY,
    user_id         VARCHAR(100) NOT NULL,
    event_type      VARCHAR(40) NOT NULL
                    CHECK (event_type IN ('QUESTION_ATTEMPTED', 'VIDEO_WATCHED', 'SOLUTION_VIEWED', 'FEED_SKIPPED')),
    topic_id        VARCHAR(100) NOT NULL,
    entity_id       VARCHAR(100) NOT NULL,
    metrics_json    JSONB NOT NULL,
    event_timestamp TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_telemetry_topic_time
    ON telemetry_events (topic_id, event_timestamp DESC);
