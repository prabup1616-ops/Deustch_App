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
if (fs.existsSync(WEB_DIST_DIR)) {
  const relDist = path.relative(process.cwd(), WEB_DIST_DIR);
  app.use('/*', serveStatic({ root: relDist }));
  app.get('*', (c) => {
    const indexPath = path.join(WEB_DIST_DIR, 'index.html');
    if (fs.existsSync(indexPath)) return c.html(fs.readFileSync(indexPath, 'utf8'));
    return c.text('Not found', 404);
  });
}

const port = Number(process.env.PORT || 3001);
serve({ fetch: app.fetch, port }, () => {
  console.log(`Deutsch Buddy API listening on http://localhost:${port}`);
});
