import crypto from 'node:crypto';

export const PBKDF2_ITERATIONS = 260_000;
export const SESSION_COOKIE = 'db_session';
const SESSION_TTL_MS = 7 * 24 * 60 * 60 * 1000;

// shortcut: falls back to a random per-process secret when SESSION_SECRET isn't set; set SESSION_SECRET in Railway for persistent sessions across restarts.
const SESSION_SECRET = process.env.SESSION_SECRET || crypto.randomBytes(32).toString('hex');

export interface PublicUser {
  player_id: string;
  username: string;
  name: string;
  email: string;
  avatar: string;
  role: 'user' | 'tutor' | 'master';
  is_master: boolean;
  is_tutor: boolean;
  batch_codes: string[];
}

export function normalizeUsername(raw: string): string {
  return raw
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9_]/g, '_')
    .replace(/_+/g, '_')
    .replace(/^_|_$/g, '');
}

/** Matches Python auth_service.py format: pbkdf2_sha256$<iters>$<salt_hex>$<dk_hex> */
export function hashPassword(password: string): string {
  const salt = crypto.randomBytes(16);
  const dk = crypto.pbkdf2Sync(password, salt, PBKDF2_ITERATIONS, 32, 'sha256');
  return `pbkdf2_sha256$${PBKDF2_ITERATIONS}$${salt.toString('hex')}$${dk.toString('hex')}`;
}

export function verifyPassword(password: string, storedHash: string): boolean {
  if (!password || !storedHash) return false;
  const parts = storedHash.split('$');
  if (parts.length !== 4 || parts[0] !== 'pbkdf2_sha256') return false;
  const iterations = Number.parseInt(parts[1], 10);
  if (!Number.isFinite(iterations) || iterations < 1) return false;
  try {
    const salt = Buffer.from(parts[2], 'hex');
    const expected = Buffer.from(parts[3], 'hex');
    if (salt.length === 0 || expected.length === 0) return false;
    const computed = crypto.pbkdf2Sync(password, salt, iterations, expected.length, 'sha256');
    return computed.length === expected.length && crypto.timingSafeEqual(computed, expected);
  } catch {
    return false;
  }
}

export function signSession(user: PublicUser): string {
  const payload = Buffer.from(
    JSON.stringify({ user, exp: Date.now() + SESSION_TTL_MS }),
    'utf8'
  ).toString('base64url');
  const sig = crypto.createHmac('sha256', SESSION_SECRET).update(payload).digest('base64url');
  return `${payload}.${sig}`;
}

export function verifySession(token: string | undefined): PublicUser | null {
  if (!token) return null;
  const dot = token.indexOf('.');
  if (dot <= 0) return null;
  const payload = token.slice(0, dot);
  const sig = token.slice(dot + 1);
  const expected = crypto.createHmac('sha256', SESSION_SECRET).update(payload).digest('base64url');
  const a = Buffer.from(sig);
  const b = Buffer.from(expected);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return null;
  try {
    const parsed = JSON.parse(Buffer.from(payload, 'base64url').toString('utf8'));
    if (!parsed?.user?.player_id || typeof parsed.exp !== 'number' || Date.now() > parsed.exp) {
      return null;
    }
    return parsed.user as PublicUser;
  } catch {
    return null;
  }
}
