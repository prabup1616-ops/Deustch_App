import assert from 'node:assert/strict';
import { hashPassword, verifyPassword, signSession, verifySession, normalizeUsername } from './auth.js';
import { BLOCK_DURATION_MS, isObviousJunkTopic, nextStrikeState } from './topicGuard.js';

// Password hash round-trip & rejection
const h = hashPassword('S3cret!Pass');
assert.ok(h.startsWith('pbkdf2_sha256$260000$'));
assert.equal(verifyPassword('S3cret!Pass', h), true);
assert.equal(verifyPassword('wrong', h), false);
assert.equal(verifyPassword('S3cret!Pass', 'bad$format'), false);

// Session cookie round-trip & tamper rejection
const user = {
  player_id: 'alice',
  username: 'alice',
  name: 'Alice',
  email: '',
  avatar: '🦁',
  role: 'user' as const,
  is_master: false,
  is_tutor: false,
  batch_codes: [],
};
const tok = signSession(user);
assert.deepEqual(verifySession(tok), user);
assert.equal(verifySession(tok + 'x'), null);
assert.equal(verifySession('invalid'), null);

// Username normalization
assert.equal(normalizeUsername('  Max Mustermann! '), 'max_mustermann');

// Topic guard: obvious junk & 3-strike escalation
assert.equal(isObviousJunkTopic(''), true);
assert.equal(isObviousJunkTopic('a'), true);
assert.equal(isObviousJunkTopic('aaaaaa'), true);
assert.equal(isObviousJunkTopic('12345!!!'), true);
assert.equal(isObviousJunkTopic('Relativsätze'), false);
assert.equal(isObviousJunkTopic('Ordering food'), false);

const t0 = 1_000_000;
const s1 = nextStrikeState({ strikes: 0, blockedUntil: 0, lastStrikeAt: 0 }, t0);
assert.equal(s1.action, 'flag');
assert.equal(s1.next.strikes, 1);
assert.equal(s1.next.blockedUntil, 0);

const s2 = nextStrikeState(s1.next, t0 + 10_000);
assert.equal(s2.action, 'warn');
assert.equal(s2.next.strikes, 2);

const s3 = nextStrikeState(s2.next, t0 + 20_000);
assert.equal(s3.action, 'block');
assert.equal(s3.next.strikes, 3);
assert.equal(s3.next.blockedUntil, t0 + 20_000 + BLOCK_DURATION_MS);

// Resets cleanly after block expires
const sAfter = nextStrikeState(s3.next, s3.next.blockedUntil + 1);
assert.equal(sAfter.action, 'flag');
assert.equal(sAfter.next.strikes, 1);

console.log('api selfcheck passed');
