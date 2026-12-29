import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { serve } from '@hono/node-server';
import { serveStatic } from '@hono/node-server/serve-static';
import { Hono } from 'hono';
import { getCookie, setCookie, deleteCookie } from 'hono/cookie';
import pg from 'pg';
import {
  SESSION_COOKIE,
  type PublicUser,
  hashPassword,
  normalizeUsername,
  signSession,
  verifyPassword,
  verifySession,
} from './auth.js';
import {
  FRIEND_LEVELS,
  FRIEND_PERSONAS,
  FRIEND_SCENARIOS,
  createLiveFriendToken,
} from './liveFriend.js';
import {
  evaluateSpeaking,
  evaluateWriting,
  extractScoreOutOf10,
  generateLsrwExercise,
  isGermanLearningTopic,
} from './gemini.js';
import { isObviousJunkTopic, nextStrikeState } from './topicGuard.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT_DIR = path.resolve(__dirname, '../..');
const DATA_DIR = path.join(ROOT_DIR, 'data');
const WEB_DIST_DIR = path.join(ROOT_DIR, 'web', 'dist');
const LIVE_FRIEND_HTML = path.join(ROOT_DIR, 'static', 'templates', 'live_friend.html');

// Load local .env if present (Railway injects env vars directly)
const envPath = path.join(ROOT_DIR, '.env');
if (fs.existsSync(envPath) && typeof process.loadEnvFile === 'function') {
  try {
    process.loadEnvFile(envPath);
  } catch {
    // Ignore parse errors when platform env vars already exist
  }
}

const DAILY_LIMIT_SEC = 30 * 60;
const ALLOWED_DATA_FILES = new Set([
  'questions_bank.json',
  'gender_questions_bank.json',
  'b1_syllabus.json',
  'german_phrases.json',
]);

const DATABASE_URL = (process.env.DATABASE_URL || process.env.POSTGRES_URL || '').trim();
const pool = DATABASE_URL
  ? new pg.Pool({ connectionString: DATABASE_URL, max: 8, idleTimeoutMillis: 30_000 })
  : null;

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

function getClientIp(headers: Headers): string {
  for (const h of ['cf-connecting-ip', 'x-real-ip', 'x-forwarded-for']) {
    const val = headers.get(h);
    if (val) return val.split(',')[0].trim().slice(0, 64);
  }
  return '127.0.0.1';
}

function isHttps(headers: Headers): boolean {
  return (headers.get('x-forwarded-proto') || '').split(',')[0].trim() === 'https';
}

async function getQuotaStatus(ip: string, user: PublicUser | null) {
  if (user?.is_master) {
    return {
      ip: 'master',
      seconds_used: 0,
      seconds_remaining: 999999,
      limit_exceeded: false,
      unlimited: true,
    };
  }
  let used = 0;
  if (pool) {
    const r = await pool.query(
      'SELECT seconds_used FROM ip_usage_daily WHERE ip_address = $1 AND usage_date = $2',
      [ip, todayIso()]
    );
    used = Number(r.rows[0]?.seconds_used || 0);
  }
  const remaining = Math.max(0, DAILY_LIMIT_SEC - used);
  return {
    ip,
    seconds_used: used,
    seconds_remaining: remaining,
    limit_exceeded: remaining <= 0,
    unlimited: false,
  };
}

const app = new Hono();

app.onError((err, c) => {
  console.error('API error:', err);
  const code = (err as { code?: string })?.code;
  const msg =
    code === 'ENOTFOUND' || code === 'ECONNRESET' || code === 'ETIMEDOUT'
      ? 'Database is unreachable right now. Check your internet connection and try again.'
      : 'Server error. Please try again.';
  return c.json({ error: msg }, code === 'ENOTFOUND' ? 503 : 500);
});

app.get('/api/health', async (c) => {
  let db = false;
  if (pool) {
    try {
      await pool.query('SELECT 1');
      db = true;
    } catch {
      db = false;
    }
  }
  return c.json({ ok: true, db });
});

app.get('/api/auth/me', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ user: null });
  const quota = await getQuotaStatus(getClientIp(c.req.raw.headers), user);
  return c.json({ user, quota });
});

app.post('/api/auth/login', async (c) => {
  if (!pool) return c.json({ error: 'Database is not configured.' }, 503);
  const body = await c.req.json().catch(() => ({}));
  const rawId = String(body.username || body.identifier || '').trim();
  const password = String(body.password || '');
  if (!rawId || !password) {
    return c.json({ error: 'Please enter both username (or email) and password.' }, 400);
  }
  const clean = rawId.toLowerCase();
  const norm = rawId.includes('@') ? clean : normalizeUsername(rawId);

  const res = await pool.query(
    `SELECT player_id, username, display_name, email, avatar, password_hash, role
     FROM user_accounts
     WHERE LOWER(player_id) = ANY($1) OR LOWER(username) = ANY($1)
        OR (email <> '' AND LOWER(email) = ANY($1))
     LIMIT 1`,
    [[clean, norm]]
  );
  const row = res.rows[0];
  if (!row || !verifyPassword(password, row.password_hash)) {
    return c.json({ error: 'Incorrect username/email or password.' }, 401);
  }

  const batchRes = await pool.query(
    'SELECT batch_code FROM batch_students WHERE player_id = $1',
    [row.player_id]
  );
  const roleRaw = String(row.role || 'user').toLowerCase();
  const role: PublicUser['role'] =
    roleRaw === 'master' ? 'master' : roleRaw === 'tutor' ? 'tutor' : 'user';

  const user: PublicUser = {
    player_id: row.player_id,
    username: row.username || row.player_id,
    name: row.display_name || row.username || row.player_id,
    email: row.email || '',
    avatar: row.avatar || '🦁',
    role,
    is_master: role === 'master',
    is_tutor: role === 'tutor' || role === 'master',
    batch_codes: batchRes.rows.map((r) => String(r.batch_code)),
  };

  setCookie(c, SESSION_COOKIE, signSession(user), {
    httpOnly: true,
    sameSite: 'Lax',
    secure: isHttps(c.req.raw.headers),
    path: '/',
    maxAge: 7 * 24 * 60 * 60,
  });
  const quota = await getQuotaStatus(getClientIp(c.req.raw.headers), user);
  return c.json({ user, quota });
});

app.post('/api/auth/register', async (c) => {
  if (!pool) return c.json({ error: 'Database is not configured.' }, 503);
  const body = await c.req.json().catch(() => ({}));
  const displayName = String(body.username || '').trim();
  const password = String(body.password || '');
  const confirmPassword = String(body.confirmPassword ?? body.password ?? '');
  const email = String(body.email || '').trim().toLowerCase();
  const avatar = String(body.avatar || '🦁').slice(0, 16) || '🦁';
  const batchCode = String(body.batchCode || '').trim().toUpperCase();

  if (displayName.length < 3 || displayName.length > 40) {
    return c.json({ error: 'Username must be between 3 and 40 characters.' }, 400);
  }
  const playerId = normalizeUsername(displayName);
  if (playerId.length < 3) {
    return c.json({ error: 'Use at least 3 letters or numbers in your username.' }, 400);
  }
  if (email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    return c.json({ error: 'Please enter a valid email address.' }, 400);
  }
  if (password.length < 6) {
    return c.json({ error: 'Password must be at least 6 characters long.' }, 400);
  }
  if (password !== confirmPassword) {
    return c.json({ error: 'Passwords do not match.' }, 400);
  }

  const existing = await pool.query(
    `SELECT 1 FROM user_accounts
     WHERE LOWER(player_id) = $1 OR LOWER(username) = $1 OR ($2 <> '' AND LOWER(email) = $2)
     LIMIT 1`,
    [playerId, email]
  );
  if (existing.rowCount && existing.rowCount > 0) {
    return c.json({ error: 'That username or email is already registered.' }, 409);
  }

  const pwHash = hashPassword(password);
  const client = await pool.connect();
  const joinedBatches: string[] = [];
  try {
    await client.query('BEGIN');
    await client.query(
      `INSERT INTO user_accounts (player_id, username, display_name, email, avatar, password_hash, role)
       VALUES ($1, $2, $3, $4, $5, $6, 'user')`,
      [playerId, playerId, displayName, email, avatar, pwHash]
    );
    await client.query(
      `INSERT INTO players (player_id, name, avatar, email)
       VALUES ($1, $2, $3, $4)
       ON CONFLICT (player_id) DO UPDATE
       SET name = EXCLUDED.name, avatar = EXCLUDED.avatar`,
      [playerId, displayName, avatar, email]
    );
    if (batchCode) {
      const b = await client.query(
        'SELECT batch_code FROM tutor_batches WHERE UPPER(batch_code) = $1 LIMIT 1',
        [batchCode]
      );
      if (b.rows[0]) {
        await client.query(
          `INSERT INTO batch_students (batch_code, player_id)
           VALUES ($1, $2) ON CONFLICT DO NOTHING`,
          [b.rows[0].batch_code, playerId]
        );
        joinedBatches.push(String(b.rows[0].batch_code));
      }
    }
    await client.query('COMMIT');
  } catch (err) {
    await client.query('ROLLBACK');
    console.error('register error:', err);
    return c.json({ error: 'Could not create account right now.' }, 500);
  } finally {
    client.release();
  }

  const user: PublicUser = {
    player_id: playerId,
    username: playerId,
    name: displayName,
    email,
    avatar,
    role: 'user',
    is_master: false,
    is_tutor: false,
    batch_codes: joinedBatches,
  };
  setCookie(c, SESSION_COOKIE, signSession(user), {
    httpOnly: true,
    sameSite: 'Lax',
    secure: isHttps(c.req.raw.headers),
    path: '/',
    maxAge: 7 * 24 * 60 * 60,
  });
  const quota = await getQuotaStatus(getClientIp(c.req.raw.headers), user);
  return c.json({ user, quota }, 201);
});

app.post('/api/auth/logout', (c) => {
  deleteCookie(c, SESSION_COOKIE, { path: '/' });
  return c.json({ ok: true });
});

app.get('/api/quota', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  return c.json(await getQuotaStatus(getClientIp(c.req.raw.headers), user));
});

app.post('/api/quota/tick', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (user.is_master) return c.json(await getQuotaStatus('master', user));
  const body = await c.req.json().catch(() => ({}));
  const addSec = Math.max(0, Math.min(60, Math.floor(Number(body.seconds || 0))));
  const ip = getClientIp(c.req.raw.headers);
  if (pool && addSec > 0) {
    await pool.query(
      `INSERT INTO ip_usage_daily (ip_address, usage_date, seconds_used, last_seen_ts)
       VALUES ($1, $2, $3, $4)
       ON CONFLICT (ip_address, usage_date) DO UPDATE
       SET seconds_used = ip_usage_daily.seconds_used + EXCLUDED.seconds_used,
           last_seen_ts = EXCLUDED.last_seen_ts`,
      [ip, todayIso(), addSec, Date.now() / 1000]
    );
  }
  return c.json(await getQuotaStatus(ip, user));
});

app.get('/api/checklist', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (!pool) return c.json({ items: {} });
  const r = await pool.query(
    'SELECT topic_id, status FROM user_topic_checklist WHERE player_id = $1',
    [user.player_id]
  );
  const items: Record<string, string> = {};
  for (const row of r.rows) {
    if (row.topic_id) items[String(row.topic_id)] = String(row.status);
  }
  return c.json({ items });
});

app.post('/api/checklist', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (!pool) return c.json({ ok: false }, 503);
  const body = await c.req.json().catch(() => ({}));
  const updates: Record<string, string> =
    body.updates && typeof body.updates === 'object'
      ? body.updates
      : body.topic_id
        ? { [String(body.topic_id)]: String(body.status || 'todo') }
        : {};
  const entries = Object.entries(updates).slice(0, 200);
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    for (const [topicId, rawStatus] of entries) {
      const cleanId = topicId.trim().slice(0, 150);
      if (!cleanId) continue;
      const status = rawStatus === 'preparing' || rawStatus === 'done' ? rawStatus : 'todo';
      if (status === 'todo') {
        await client.query(
          'DELETE FROM user_topic_checklist WHERE player_id = $1 AND topic_id = $2',
          [user.player_id, cleanId]
        );
      } else {
        await client.query(
          `INSERT INTO user_topic_checklist (player_id, topic_id, status, updated_at)
           VALUES ($1, $2, $3, CURRENT_TIMESTAMP)
           ON CONFLICT (player_id, topic_id) DO UPDATE
           SET status = EXCLUDED.status, updated_at = CURRENT_TIMESTAMP`,
          [user.player_id, cleanId, status]
        );
      }
    }
    await client.query('COMMIT');
  } catch (err) {
    await client.query('ROLLBACK');
    console.error('checklist error:', err);
    return c.json({ error: 'Could not save checklist.' }, 500);
  } finally {
    client.release();
  }
  return c.json({ ok: true });
});

app.get('/api/scores', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  const category = c.req.query('category') === 'gender' ? 'gender' : 'pronoun';
  if (!pool) return c.json({ leaderboard: [], recent: [] });

  const [lb, recent] = await Promise.all([
    pool.query(
      `SELECT
         s.player_id,
         COALESCE(ua.display_name, p.name, s.player_id) AS name,
         COALESCE(ua.avatar, p.avatar, '🦁') AS avatar,
         COUNT(*)::int AS attempts,
         ROUND(AVG(s.score::numeric), 2)::float AS avg_score,
         MAX(s.score)::int AS best_score,
         SUM(CASE WHEN s.score = s.total AND s.total > 0 THEN 1 ELSE 0 END)::int AS perfects
       FROM player_scores s
       LEFT JOIN user_accounts ua ON ua.player_id = s.player_id
       LEFT JOIN players p ON p.player_id = s.player_id
       WHERE s.category = $1
       GROUP BY s.player_id, ua.display_name, p.name, ua.avatar, p.avatar
       ORDER BY avg_score DESC, perfects DESC, attempts DESC
       LIMIT 20`,
      [category]
    ),
    pool.query(
      `SELECT id, score, total, topics, date, created_at
       FROM player_scores
       WHERE player_id = $1 AND category = $2
       ORDER BY created_at DESC
       LIMIT 10`,
      [user.player_id, category]
    ),
  ]);
  return c.json({ leaderboard: lb.rows, recent: recent.rows });
});

app.post('/api/scores', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (!pool) return c.json({ ok: false }, 503);
  const body = await c.req.json().catch(() => ({}));
  const category = body.category === 'gender' ? 'gender' : 'pronoun';
  const total = Math.max(1, Math.min(50, Math.floor(Number(body.total || 5))));
  const score = Math.max(0, Math.min(total, Math.floor(Number(body.score || 0))));
  const topics = String(body.topics || '').slice(0, 300);

  await pool.query(
    `INSERT INTO player_scores (player_id, category, score, total, topics, date)
     VALUES ($1, $2, $3, $4, $5, $6)`,
    [user.player_id, category, score, total, topics, todayIso()]
  );
  return c.json({ ok: true });
});

app.post('/api/flag', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (!pool) return c.json({ ok: false }, 503);
  const body = await c.req.json().catch(() => ({}));
  await pool.query(
    `INSERT INTO flagged_questions (player_id, module, topic, question_preview, note, status)
     VALUES ($1, $2, $3, $4, $5, 'open')`,
    [
      user.player_id,
      String(body.module || 'quiz').slice(0, 50),
      String(body.topic || '').slice(0, 200),
      String(body.question_preview || '').slice(0, 1000),
      String(body.note || '').slice(0, 500),
    ]
  );
  return c.json({ ok: true });
});

app.get('/api/live-friend/meta', (c) => {
  return c.json({
    personas: Object.values(FRIEND_PERSONAS),
    levels: FRIEND_LEVELS,
    scenarios: Object.entries(FRIEND_SCENARIOS).map(([id, s]) => ({ id, label: s.label })),
  });
});

app.post('/api/live-friend/token', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  const body = await c.req.json().catch(() => ({}));
  const userApiKey = String(body.apiKey || '').trim();
  const usingSharedKey = !userApiKey;

  if (usingSharedKey && !user.is_master) {
    const quota = await getQuotaStatus(getClientIp(c.req.raw.headers), user);
    if (quota.limit_exceeded) {
      return c.json(
        { error: 'Daily 30-minute shared demo limit reached. Please add your own Gemini API key.' },
        429
      );
    }
  }

  const apiKey = userApiKey || (process.env.GEMINI_API_KEY || '').trim();
  if (!apiKey) {
    return c.json({ error: 'No Gemini API key is configured. Please enter your own key.' }, 400);
  }

  let learnedTopics: string[] = [];
  if (pool) {
    const t = await pool.query(
      'SELECT topic FROM learned_topics WHERE player_id = $1 ORDER BY added_at DESC LIMIT 5',
      [user.player_id]
    );
    learnedTopics = t.rows.map((r) => String(r.topic)).filter(Boolean);
  }

  try {
    const session = await createLiveFriendToken({
      apiKey,
      personaId: String(body.personaId || 'lukas'),
      level: String(body.level || 'B1'),
      scenarioId: String(body.scenarioId || 'free_talk'),
      learnerName: user.name,
      learnedTopics,
      gentleCorrections: body.gentleCorrections !== false,
      customTopic: String(body.customTopic || ''),
    });
    return c.json(session);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    if (/429|quota|resource_exhausted/i.test(msg)) {
      return c.json({ error: 'Rate limit reached. Please wait a moment or use your own API key.' }, 429);
    }
    if (/api.?key|unauthenticated|invalid/i.test(msg)) {
      return c.json({ error: 'API key could not be verified.' }, 401);
    }
    console.error('live-friend token error:', err);
    return c.json({ error: 'Could not start the voice call right now.' }, 500);
  }
});

// ============================================================================
// PHASE 2: LSRW (Lesen / Schreiben / Hören / Sprechen)
// ============================================================================

async function resolveAiKey(user: PublicUser, headers: Headers, userKey: string): Promise<{ apiKey?: string; error?: string; status?: number }> {
  const own = userKey.trim();
  if (own) return { apiKey: own };
  if (!user.is_master) {
    const quota = await getQuotaStatus(getClientIp(headers), user);
    if (quota.limit_exceeded) {
      return { error: 'Daily 30-minute shared demo limit reached. Please enter your own Gemini API key.', status: 429 };
    }
  }
  const shared = (process.env.GEMINI_API_KEY || '').trim();
  if (!shared) return { error: 'No Gemini API key is configured. Please enter your own key.', status: 400 };
  return { apiKey: shared };
}

function lsrwErrorStatus(err: unknown): { msg: string; status: 401 | 429 | 500 } {
  const raw = err instanceof Error ? err.message : String(err);
  if (/429|quota|resource_exhausted/i.test(raw)) {
    return { msg: 'AI rate limit reached. Wait a moment or enter your own Gemini API key.', status: 429 };
  }
  if (/api.?key|unauthenticated|invalid/i.test(raw)) {
    return { msg: 'Gemini API key could not be verified.', status: 401 };
  }
  return { msg: 'Could not generate right now. Please try again.', status: 500 };
}

app.get('/api/lsrw/topics', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (!pool) return c.json({ topics: [], cached: {} });
  const r = await pool.query(
    'SELECT topic, added_at FROM learned_topics WHERE player_id = $1 ORDER BY added_at ASC',
    [user.player_id]
  );
  const topics = r.rows.map((row) => String(row.topic)).filter(Boolean);
  const cached: Record<string, string[]> = {};
  if (topics.length > 0) {
    const cRes = await pool.query(
      'SELECT LOWER(topic) AS t, LOWER(module) AS m FROM exercise_bank WHERE LOWER(topic) = ANY($1) GROUP BY LOWER(topic), LOWER(module)',
      [topics.map((t) => t.toLowerCase())]
    );
    for (const row of cRes.rows) {
      const k = String(row.t);
      if (!cached[k]) cached[k] = [];
      cached[k].push(String(row.m));
    }
  }
  return c.json({ topics, cached });
});

// Load known B1 syllabus topics once so valid syllabus picks skip AI checks (0 ms)
const KNOWN_SYLLABUS_TOPICS = new Set<string>();
try {
  const sylRaw = JSON.parse(fs.readFileSync(path.join(DATA_DIR, 'b1_syllabus.json'), 'utf8')) as {
    parts?: { categories?: { topics?: { label?: string; lsrw_topic?: string }[] }[] }[];
  };
  for (const part of sylRaw.parts || []) {
    for (const cat of part.categories || []) {
      for (const t of cat.topics || []) {
        if (t.label) KNOWN_SYLLABUS_TOPICS.add(t.label.trim().toLowerCase());
        if (t.lsrw_topic) KNOWN_SYLLABUS_TOPICS.add(t.lsrw_topic.trim().toLowerCase());
      }
    }
  }
} catch {
  // Ignore if syllabus file missing
}

let guardTableReady = false;
async function ensureGuardTable() {
  if (guardTableReady || !pool) return;
  await pool.query(`
    CREATE TABLE IF NOT EXISTS topic_guard_strikes (
      ip_address VARCHAR(64) PRIMARY KEY,
      strikes INT NOT NULL DEFAULT 0,
      blocked_until BIGINT NOT NULL DEFAULT 0,
      last_strike_at BIGINT NOT NULL DEFAULT 0
    )
  `);
  guardTableReady = true;
}

async function getActiveIpBlock(ip: string): Promise<number> {
  if (!pool) return 0;
  await ensureGuardTable();
  const r = await pool.query('SELECT blocked_until FROM topic_guard_strikes WHERE ip_address = $1', [
    ip,
  ]);
  const until = Number(r.rows[0]?.blocked_until || 0);
  return until > Date.now() ? until : 0;
}

async function recordInvalidTopicStrike(ip: string, playerId: string, topic: string) {
  const now = Date.now();
  let prev = { strikes: 0, blockedUntil: 0, lastStrikeAt: 0 };
  if (pool) {
    await ensureGuardTable();
    const r = await pool.query(
      'SELECT strikes, blocked_until, last_strike_at FROM topic_guard_strikes WHERE ip_address = $1',
      [ip]
    );
    if (r.rows[0]) {
      prev = {
        strikes: Number(r.rows[0].strikes || 0),
        blockedUntil: Number(r.rows[0].blocked_until || 0),
        lastStrikeAt: Number(r.rows[0].last_strike_at || 0),
      };
    }
  }
  const outcome = nextStrikeState(prev, now);
  if (pool) {
    await pool.query(
      `INSERT INTO topic_guard_strikes (ip_address, strikes, blocked_until, last_strike_at)
       VALUES ($1, $2, $3, $4)
       ON CONFLICT (ip_address) DO UPDATE
       SET strikes = EXCLUDED.strikes, blocked_until = EXCLUDED.blocked_until, last_strike_at = EXCLUDED.last_strike_at`,
      [ip, outcome.next.strikes, outcome.next.blockedUntil, outcome.next.lastStrikeAt]
    );
    await pool
      .query(
        `INSERT INTO flagged_questions (player_id, module, topic, question_preview, note, status)
         VALUES ($1, 'topic_guard', $2, $3, $4, 'open')`,
        [playerId, topic.slice(0, 200), `Strike ${outcome.next.strikes} (${ip})`, outcome.action]
      )
      .catch(() => {});
  }
  return outcome;
}

app.post('/api/lsrw/topics', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (!pool) return c.json({ ok: false }, 503);
  const ip = getClientIp(c.req.raw.headers);

  if (!user.is_master) {
    const blockedUntil = await getActiveIpBlock(ip);
    if (blockedUntil > 0) {
      const mins = Math.max(1, Math.ceil((blockedUntil - Date.now()) / 60_000));
      return c.json(
        {
          error: `Your IP is temporarily blocked for ${mins} more minute(s) due to repeated irrelevant topics.`,
          guard: 'block',
        },
        429
      );
    }
  }

  const body = await c.req.json().catch(() => ({}));
  const topic = String(body.topic || '').trim().slice(0, 200);
  if (!topic) return c.json({ error: 'Topic is required.' }, 400);

  // Validate custom topics (skip AI check for known B1 syllabus topics)
  if (!KNOWN_SYLLABUS_TOPICS.has(topic.toLowerCase())) {
    let valid = !isObviousJunkTopic(topic);
    if (valid) {
      const apiKey = String(body.apiKey || '').trim() || (process.env.GEMINI_API_KEY || '').trim();
      if (apiKey) valid = await isGermanLearningTopic(apiKey, topic);
    }
    if (!valid) {
      if (user.is_master) {
        return c.json(
          {
            error:
              'Flagged: Please enter a relevant topic about German language learning (master accounts are exempt from IP blocking).',
            guard: 'flag',
          },
          400
        );
      }
      const outcome = await recordInvalidTopicStrike(ip, user.player_id, topic);
      return c.json(
        { error: outcome.message, guard: outcome.action },
        outcome.action === 'block' ? 429 : 400
      );
    }
  }

  await pool.query(
    'INSERT INTO learned_topics (player_id, topic) VALUES ($1, $2) ON CONFLICT (player_id, topic) DO NOTHING',
    [user.player_id, topic]
  );
  return c.json({ ok: true, topic });
});

app.delete('/api/lsrw/topics', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (!pool) return c.json({ ok: false }, 503);
  const topic = String(c.req.query('topic') || '').trim();
  if (!topic) return c.json({ error: 'Topic is required.' }, 400);
  await pool.query('DELETE FROM learned_topics WHERE player_id = $1 AND LOWER(topic) = LOWER($2)', [
    user.player_id,
    topic,
  ]);
  return c.json({ ok: true });
});

const LSRW_MODULES = new Set(['reading', 'writing', 'listening_easy', 'listening_real', 'speaking']);

app.post('/api/lsrw/generate', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (!user.is_master) {
    const blockedUntil = await getActiveIpBlock(getClientIp(c.req.raw.headers));
    if (blockedUntil > 0) {
      const mins = Math.max(1, Math.ceil((blockedUntil - Date.now()) / 60_000));
      return c.json(
        { error: `Your IP is temporarily blocked for ${mins} more minute(s) due to repeated irrelevant topics.` },
        429
      );
    }
  }
  const body = await c.req.json().catch(() => ({}));
  const mod = String(body.module || 'reading');
  if (!LSRW_MODULES.has(mod)) return c.json({ error: 'Invalid module.' }, 400);
  const rawTopics = Array.isArray(body.topics) ? body.topics : [String(body.topic || '')];
  const topics = rawTopics.map((t: unknown) => String(t).trim()).filter(Boolean).slice(0, 6);
  if (topics.length === 0) return c.json({ error: 'Please select or add at least one topic.' }, 400);
  const cacheKey = topics.join(', ');
  const force = Boolean(body.force);

  // Instant SQL cache check (0ms vs Gemini call)
  if (!force && pool) {
    const cached = await pool.query(
      `SELECT exercise_data FROM exercise_bank
       WHERE LOWER(module) = LOWER($1) AND LOWER(topic) = LOWER($2)
       ORDER BY created_at DESC LIMIT 1`,
      [mod, cacheKey]
    );
    if (cached.rows[0]?.exercise_data) {
      return c.json({ data: cached.rows[0].exercise_data, cached: true });
    }
  }

  const keyRes = await resolveAiKey(user, c.req.raw.headers, String(body.apiKey || ''));
  if (!keyRes.apiKey) return c.json({ error: keyRes.error }, (keyRes.status || 400) as 400 | 429);

  try {
    const data = await generateLsrwExercise({
      apiKey: keyRes.apiKey,
      module: mod as 'reading' | 'writing' | 'listening_easy' | 'listening_real' | 'speaking',
      topics,
      exclude: Array.isArray(body.exclude) ? body.exclude.map(String) : [],
      prior: Array.isArray(body.prior) ? body.prior.map(String) : [],
    });
    if (pool) {
      await pool
        .query('INSERT INTO exercise_bank (module, topic, exercise_data) VALUES ($1, $2, $3)', [
          mod,
          cacheKey,
          JSON.stringify(data),
        ])
        .catch(() => {});
    }
    return c.json({ data, cached: false });
  } catch (err) {
    console.error('lsrw generate error:', err);
    const e = lsrwErrorStatus(err);
    return c.json({ error: e.msg }, e.status);
  }
});

app.post('/api/lsrw/evaluate-writing', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  const body = await c.req.json().catch(() => ({}));
  const userText = String(body.userText || '').trim();
  if (userText.length < 10) return c.json({ error: 'Please write at least a couple of sentences first.' }, 400);
  const topics = Array.isArray(body.topics) ? body.topics.map(String).filter(Boolean) : [];
  const keyRes = await resolveAiKey(user, c.req.raw.headers, String(body.apiKey || ''));
  if (!keyRes.apiKey) return c.json({ error: keyRes.error }, (keyRes.status || 400) as 400 | 429);

  try {
    const feedback = await evaluateWriting({
      apiKey: keyRes.apiKey,
      promptData: body.promptData || {},
      userText,
      topics,
    });
    const score = extractScoreOutOf10(feedback);
    if (pool) {
      await pool
        .query(
          `INSERT INTO lsrw_submissions (player_id, module, topic, prompt_data, user_submission, feedback, score, total)
           VALUES ($1, 'writing', $2, $3, $4, $5, $6, 10)`,
          [user.player_id, topics.join(', ').slice(0, 200), JSON.stringify(body.promptData || {}), userText, feedback, score]
        )
        .catch(() => {});
    }
    return c.json({ feedback, score, total: 10 });
  } catch (err) {
    console.error('evaluate-writing error:', err);
    const e = lsrwErrorStatus(err);
    return c.json({ error: e.msg }, e.status);
  }
});

app.post('/api/lsrw/evaluate-speaking', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  const body = await c.req.json().catch(() => ({}));
  const typedText = String(body.typedText || '').trim();
  const audioBase64 = String(body.audioBase64 || '').trim();
  if (!typedText && !audioBase64) {
    return c.json({ error: 'Please record audio or type your spoken answer first.' }, 400);
  }
  const keyRes = await resolveAiKey(user, c.req.raw.headers, String(body.apiKey || ''));
  if (!keyRes.apiKey) return c.json({ error: keyRes.error }, (keyRes.status || 400) as 400 | 429);

  try {
    const feedback = await evaluateSpeaking({
      apiKey: keyRes.apiKey,
      topic: String(body.topic || 'Allgemein'),
      grammarFocus: String(body.grammarFocus || 'B1-Grammatik'),
      typedText: typedText || undefined,
      audioBase64: audioBase64 || undefined,
      audioMime: String(body.audioMime || 'audio/webm'),
    });
    const score = extractScoreOutOf10(feedback);
    if (pool) {
      await pool
        .query(
          `INSERT INTO lsrw_submissions (player_id, module, topic, prompt_data, user_submission, feedback, score, total)
           VALUES ($1, 'speaking', $2, $3, $4, $5, $6, 10)`,
          [
            user.player_id,
            String(body.topic || 'Speaking').slice(0, 200),
            JSON.stringify({ grammarFocus: body.grammarFocus || '' }),
            typedText || '[audio recording]',
            feedback,
            score,
          ]
        )
        .catch(() => {});
    }
    return c.json({ feedback, score, total: 10 });
  } catch (err) {
    console.error('evaluate-speaking error:', err);
    const e = lsrwErrorStatus(err);
    return c.json({ error: e.msg }, e.status);
  }
});

app.get('/api/lsrw/submissions', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (!pool) return c.json({ items: [] });
  const mod = c.req.query('module');
  const r = mod
    ? await pool.query(
        `SELECT id, module, topic, score, total, feedback, user_submission, created_at
         FROM lsrw_submissions WHERE player_id = $1 AND module = $2 ORDER BY created_at DESC LIMIT 20`,
        [user.player_id, mod]
      )
    : await pool.query(
        `SELECT id, module, topic, score, total, feedback, user_submission, created_at
         FROM lsrw_submissions WHERE player_id = $1 ORDER BY created_at DESC LIMIT 20`,
        [user.player_id]
      );
  return c.json({ items: r.rows });
});

app.post('/api/lsrw/submissions', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (!pool) return c.json({ ok: false }, 503);
  const body = await c.req.json().catch(() => ({}));
  const mod = String(body.module || 'reading').slice(0, 50);
  const total = Math.max(1, Math.min(50, Math.floor(Number(body.total || 10))));
  const score = Math.max(0, Math.min(total, Math.floor(Number(body.score || 0))));
  await pool.query(
    `INSERT INTO lsrw_submissions (player_id, module, topic, prompt_data, user_submission, feedback, score, total)
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8)`,
    [
      user.player_id,
      mod,
      String(body.topic || '').slice(0, 200),
      JSON.stringify(body.promptData || {}),
      String(body.userSubmission || ''),
      String(body.feedback || ''),
      score,
      total,
    ]
  );
  return c.json({ ok: true });
});

// ============================================================================
// PHASE 2: PROGRESS / ANALYTICS
// ============================================================================

app.get('/api/progress', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user) return c.json({ error: 'Unauthorized' }, 401);
  if (!pool) {
    return c.json({
      readiness_pct: 0,
      modules: { reading: 0, writing: 0, listening: 0, speaking: 0 },
      topics: [],
      quizzes: { pronoun_avg: 0, pronoun_runs: 0, gender_avg: 0, gender_runs: 0 },
      checklist: { done: 0, preparing: 0 },
      recent_lsrw: [],
    });
  }

  const [modRes, topicRes, quizRes, chkRes, recentRes] = await Promise.all([
    pool.query(
      `SELECT LOWER(module) AS m, ROUND(AVG(CASE WHEN total > 0 THEN (score::numeric / total) * 100 ELSE 0 END))::int AS pct, COUNT(*)::int AS cnt
       FROM lsrw_submissions WHERE player_id = $1 GROUP BY LOWER(module)`,
      [user.player_id]
    ),
    pool.query(
      `SELECT topic, COUNT(*)::int AS attempts,
              ROUND(AVG(CASE WHEN total > 0 THEN (score::numeric / total) * 100 ELSE 0 END))::int AS mean_pct,
              MAX(created_at) AS last_at
       FROM lsrw_submissions WHERE player_id = $1 AND topic <> ''
       GROUP BY topic ORDER BY mean_pct ASC`,
      [user.player_id]
    ),
    pool.query(
      `SELECT category, COUNT(*)::int AS runs, ROUND(AVG(score::numeric), 2)::float AS avg_score
       FROM player_scores WHERE player_id = $1 AND category IN ('pronoun', 'gender') GROUP BY category`,
      [user.player_id]
    ),
    pool.query(
      `SELECT status, COUNT(*)::int AS cnt FROM user_topic_checklist WHERE player_id = $1 GROUP BY status`,
      [user.player_id]
    ),
    pool.query(
      `SELECT id, module, topic, score, total, created_at
       FROM lsrw_submissions WHERE player_id = $1 ORDER BY created_at DESC LIMIT 12`,
      [user.player_id]
    ),
  ]);

  const modMap = new Map<string, number>();
  for (const r of modRes.rows) modMap.set(String(r.m), Number(r.pct || 0));
  const listeningPct = Math.round(
    ((modMap.get('listening') ?? modMap.get('listening_easy') ?? modMap.get('listening_real') ?? 0) +
      (modMap.has('listening_easy') && modMap.has('listening_real')
        ? modMap.get('listening_real')!
        : modMap.get('listening') ?? modMap.get('listening_easy') ?? modMap.get('listening_real') ?? 0)) /
      2
  );
  const modules = {
    reading: modMap.get('reading') || 0,
    writing: modMap.get('writing') || 0,
    listening: listeningPct,
    speaking: modMap.get('speaking') || 0,
  };
  const vals = Object.values(modules);
  const readiness_pct = Math.round(vals.reduce((a, b) => a + b, 0) / vals.length);

  const quizzes = { pronoun_avg: 0, pronoun_runs: 0, gender_avg: 0, gender_runs: 0 };
  for (const r of quizRes.rows) {
    if (r.category === 'pronoun') {
      quizzes.pronoun_avg = Number(r.avg_score || 0);
      quizzes.pronoun_runs = Number(r.runs || 0);
    } else if (r.category === 'gender') {
      quizzes.gender_avg = Number(r.avg_score || 0);
      quizzes.gender_runs = Number(r.runs || 0);
    }
  }

  const checklist = { done: 0, preparing: 0 };
  for (const r of chkRes.rows) {
    if (r.status === 'done') checklist.done = Number(r.cnt || 0);
    if (r.status === 'preparing') checklist.preparing = Number(r.cnt || 0);
  }

  return c.json({
    readiness_pct,
    modules,
    topics: topicRes.rows,
    quizzes,
    checklist,
    recent_lsrw: recentRes.rows,
  });
});

// ============================================================================
// PHASE 2: TUTOR DASHBOARD (role: tutor | master)
// ============================================================================

app.get('/api/tutor/batches', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_tutor) return c.json({ error: 'Tutor access required.' }, 403);
  if (!pool) return c.json({ batches: [] });
  const r = user.is_master
    ? await pool.query(
        'SELECT batch_code, batch_name, tutor_id, assigned_topic, assigned_note, created_at FROM tutor_batches ORDER BY created_at DESC'
      )
    : await pool.query(
        'SELECT batch_code, batch_name, tutor_id, assigned_topic, assigned_note, created_at FROM tutor_batches WHERE tutor_id = $1 ORDER BY created_at DESC',
        [user.player_id]
      );
  return c.json({ batches: r.rows });
});

app.post('/api/tutor/batches', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_tutor) return c.json({ error: 'Tutor access required.' }, 403);
  if (!pool) return c.json({ error: 'Database unavailable.' }, 503);
  const body = await c.req.json().catch(() => ({}));
  const name = String(body.batchName || '').trim().slice(0, 120);
  if (!name) return c.json({ error: 'Batch name is required.' }, 400);
  const rawCode = String(body.batchCode || '').trim().toUpperCase().replace(/\s+/g, '-');
  const code = (rawCode || `B1-${crypto.randomBytes(2).toString('hex').toUpperCase()}`).slice(0, 40);
  try {
    await pool.query(
      'INSERT INTO tutor_batches (batch_code, batch_name, tutor_id) VALUES ($1, $2, $3)',
      [code, name, user.player_id]
    );
    return c.json({ ok: true, batch_code: code, batch_name: name }, 201);
  } catch {
    return c.json({ error: 'Could not create batch (join code may already exist).' }, 409);
  }
});

app.post('/api/tutor/assign', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_tutor) return c.json({ error: 'Tutor access required.' }, 403);
  if (!pool) return c.json({ error: 'Database unavailable.' }, 503);
  const body = await c.req.json().catch(() => ({}));
  const code = String(body.batchCode || '').trim().toUpperCase();
  const topic = String(body.topic || '').trim().slice(0, 200);
  const note = String(body.note || '').trim().slice(0, 500);
  if (!code) return c.json({ error: 'Batch code is required.' }, 400);
  const whereClause = user.is_master
    ? 'WHERE UPPER(batch_code) = $3'
    : 'WHERE UPPER(batch_code) = $3 AND tutor_id = $4';
  const params = user.is_master ? [topic, note, code] : [topic, note, code, user.player_id];
  await pool.query(
    `UPDATE tutor_batches SET assigned_topic = $1, assigned_note = $2 ${whereClause}`,
    params
  );
  return c.json({ ok: true });
});

app.get('/api/tutor/progress/:code', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_tutor) return c.json({ error: 'Tutor access required.' }, 403);
  if (!pool) return c.json({ rows: [] });
  const code = c.req.param('code').trim().toUpperCase();
  const r = await pool.query(
    `SELECT
       bs.player_id,
       COALESCE(ua.display_name, p.name, bs.player_id) AS display_name,
       COALESCE(ua.avatar, p.avatar, '🦁') AS avatar,
       COALESCE(chk.done_cnt, 0)::int AS topics_done,
       COALESCE(chk.prep_cnt, 0)::int AS topics_preparing,
       COALESCE(sub.lsrw_cnt, 0)::int AS lsrw_attempts,
       COALESCE(sc.quiz_cnt, 0)::int AS quiz_attempts,
       COALESCE(sc.quiz_avg, 0)::float AS quiz_avg
     FROM batch_students bs
     LEFT JOIN user_accounts ua ON ua.player_id = bs.player_id
     LEFT JOIN players p ON p.player_id = bs.player_id
     LEFT JOIN (
       SELECT player_id,
         SUM(CASE WHEN status = 'done' THEN 1 ELSE 0 END) AS done_cnt,
         SUM(CASE WHEN status = 'preparing' THEN 1 ELSE 0 END) AS prep_cnt
       FROM user_topic_checklist GROUP BY player_id
     ) chk ON chk.player_id = bs.player_id
     LEFT JOIN (
       SELECT player_id, COUNT(*) AS lsrw_cnt FROM lsrw_submissions GROUP BY player_id
     ) sub ON sub.player_id = bs.player_id
     LEFT JOIN (
       SELECT player_id, COUNT(*) AS quiz_cnt, ROUND(AVG(score::numeric), 2) AS quiz_avg
       FROM player_scores WHERE category IN ('pronoun', 'gender') GROUP BY player_id
     ) sc ON sc.player_id = bs.player_id
     WHERE UPPER(bs.batch_code) = $1
     ORDER BY topics_done DESC, lsrw_attempts DESC`,
    [code]
  );
  return c.json({ rows: r.rows });
});

app.get('/api/tutor/flags', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_tutor) return c.json({ error: 'Tutor access required.' }, 403);
  if (!pool) return c.json({ flags: [] });
  const r = await pool.query(
    `SELECT id, player_id, module, topic, question_preview, note, status, created_at
     FROM flagged_questions WHERE status = 'open' ORDER BY created_at DESC LIMIT 100`
  );
  return c.json({ flags: r.rows });
});

app.post('/api/tutor/flags/:id', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_tutor) return c.json({ error: 'Tutor access required.' }, 403);
  if (!pool) return c.json({ error: 'Database unavailable.' }, 503);
  const id = Number.parseInt(c.req.param('id'), 10);
  const body = await c.req.json().catch(() => ({}));
  const status = body.status === 'dismissed' ? 'dismissed' : 'resolved';
  await pool.query('UPDATE flagged_questions SET status = $1 WHERE id = $2', [status, id]);
  return c.json({ ok: true });
});

// ============================================================================
// PHASE 2: MASTER CONTROL PANEL (role: master)
// ============================================================================

app.get('/api/master/accounts', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_master) return c.json({ error: 'Master access required.' }, 403);
  if (!pool) return c.json({ accounts: [] });
  const r = await pool.query(
    `SELECT player_id, username, display_name, email, avatar, role, created_at
     FROM user_accounts
     ORDER BY (CASE WHEN role = 'master' THEN 0 ELSE 1 END), created_at DESC`
  );
  return c.json({ accounts: r.rows });
});

app.post('/api/master/role', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_master) return c.json({ error: 'Master access required.' }, 403);
  if (!pool) return c.json({ error: 'Database unavailable.' }, 503);
  const body = await c.req.json().catch(() => ({}));
  const playerId = String(body.playerId || '').trim();
  const role = body.role === 'master' ? 'master' : body.role === 'tutor' ? 'tutor' : 'user';
  if (playerId === user.player_id && role !== 'master') {
    return c.json({ error: 'You cannot demote your own active master session.' }, 400);
  }
  await pool.query('UPDATE user_accounts SET role = $1 WHERE player_id = $2', [role, playerId]);
  return c.json({ ok: true });
});

app.post('/api/master/password', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_master) return c.json({ error: 'Master access required.' }, 403);
  if (!pool) return c.json({ error: 'Database unavailable.' }, 503);
  const body = await c.req.json().catch(() => ({}));
  const playerId = String(body.playerId || '').trim();
  const newPassword = String(body.newPassword || '');
  if (newPassword.length < 6) return c.json({ error: 'Password must be at least 6 characters.' }, 400);
  await pool.query('UPDATE user_accounts SET password_hash = $1 WHERE player_id = $2', [
    hashPassword(newPassword),
    playerId,
  ]);
  return c.json({ ok: true });
});

app.delete('/api/master/account/:id', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_master) return c.json({ error: 'Master access required.' }, 403);
  if (!pool) return c.json({ error: 'Database unavailable.' }, 503);
  await pool.query("DELETE FROM user_accounts WHERE player_id = $1 AND role <> 'master'", [
    c.req.param('id'),
  ]);
  return c.json({ ok: true });
});

app.get('/api/master/ips', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_master) return c.json({ error: 'Master access required.' }, 403);
  if (!pool) return c.json({ rows: [], limit_seconds: DAILY_LIMIT_SEC });
  const r = await pool.query(
    'SELECT ip_address, usage_date, seconds_used FROM ip_usage_daily WHERE usage_date = $1 ORDER BY seconds_used DESC',
    [todayIso()]
  );
  return c.json({ rows: r.rows, limit_seconds: DAILY_LIMIT_SEC });
});

app.post('/api/master/ips/reset', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_master) return c.json({ error: 'Master access required.' }, 403);
  if (!pool) return c.json({ error: 'Database unavailable.' }, 503);
  const body = await c.req.json().catch(() => ({}));
  const ip = body.ip ? String(body.ip).trim() : '';
  if (ip) {
    await pool.query('DELETE FROM ip_usage_daily WHERE usage_date = $1 AND ip_address = $2', [
      todayIso(),
      ip,
    ]);
  } else {
    await pool.query('DELETE FROM ip_usage_daily WHERE usage_date = $1', [todayIso()]);
  }
  return c.json({ ok: true });
});

app.post('/api/master/clear-scores', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_master) return c.json({ error: 'Master access required.' }, 403);
  if (!pool) return c.json({ error: 'Database unavailable.' }, 503);
  const body = await c.req.json().catch(() => ({}));
  await pool.query('DELETE FROM player_scores WHERE player_id = $1', [String(body.playerId || '')]);
  return c.json({ ok: true });
});

app.post('/api/master/clear-lsrw', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_master) return c.json({ error: 'Master access required.' }, 403);
  if (!pool) return c.json({ error: 'Database unavailable.' }, 503);
  const body = await c.req.json().catch(() => ({}));
  await pool.query('DELETE FROM lsrw_submissions WHERE player_id = $1', [String(body.playerId || '')]);
  return c.json({ ok: true });
});

app.post('/api/master/clear-cache', async (c) => {
  const user = verifySession(getCookie(c, SESSION_COOKIE));
  if (!user || !user.is_master) return c.json({ error: 'Master access required.' }, 403);
  if (!pool) return c.json({ error: 'Database unavailable.' }, 503);
  await pool.query('DELETE FROM exercise_bank');
  return c.json({ ok: true });
});

// Reuse existing tuned Live German Friend template verbatim
app.get('/live-friend-template', (c) => {
  if (!fs.existsSync(LIVE_FRIEND_HTML)) return c.text('Template missing', 404);
  const html = fs.readFileSync(LIVE_FRIEND_HTML, 'utf8');
  return c.html(html);
});

// Serve static quiz/syllabus JSON straight from ../data (zero duplicate copies)
app.get('/data/:file', (c) => {
  const file = c.req.param('file');
  if (!ALLOWED_DATA_FILES.has(file)) return c.text('Not found', 404);
  const full = path.join(DATA_DIR, file);
  if (!fs.existsSync(full)) return c.text('Not found', 404);
  c.header('Cache-Control', 'public, max-age=3600');
  c.header('Content-Type', 'application/json; charset=utf-8');
  return c.body(fs.readFileSync(full));
});

// Production static SPA serving (web/dist)
// Always revalidate HTML so browsers never keep a stale cached bundle after a deploy.
if (fs.existsSync(WEB_DIST_DIR)) {
  const relDist = path.relative(process.cwd(), WEB_DIST_DIR);
  const sendIndex = (c: { header: (k: string, v: string) => void; html: (b: string) => Response | Promise<Response> }) => {
    const indexPath = path.join(WEB_DIST_DIR, 'index.html');
    if (!fs.existsSync(indexPath)) return new Response('Not found', { status: 404 });
    c.header('Cache-Control', 'no-store, no-cache, must-revalidate');
    return c.html(fs.readFileSync(indexPath, 'utf8'));
  };
  app.get('/', sendIndex);
  app.use('/assets/*', async (c, next) => {
    await next();
    c.header('Cache-Control', 'public, max-age=31536000, immutable');
  });
  app.use('/*', serveStatic({ root: relDist }));
  app.get('*', sendIndex);
}

const port = Number(process.env.PORT || 3001);
serve({ fetch: app.fetch, port }, () => {
  console.log(`Deutsch Buddy API listening on http://localhost:${port}`);
});
