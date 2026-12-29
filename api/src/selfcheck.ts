import assert from 'node:assert/strict';
import { hashPassword, verifyPassword, signSession, verifySession, normalizeUsername } from './auth.js';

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

console.log('api selfcheck passed');
