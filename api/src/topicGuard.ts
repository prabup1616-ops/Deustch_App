export const BLOCK_DURATION_MS = 30 * 60 * 1000;

export interface StrikeState {
  strikes: number;
  blockedUntil: number;
  lastStrikeAt: number;
}

/** Fast local check for obvious junk/gibberish before hitting Gemini. */
export function isObviousJunkTopic(raw: string): boolean {
  const s = raw.trim();
  if (s.length < 2 || s.length > 120) return true;
  const letters = s.match(/\p{L}/gu) || [];
  if (letters.length < 2) return true;
  // Single repeated character like "aaaa" or "xxxx"
  if (new Set(letters.map((c) => c.toLowerCase())).size === 1) return true;
  return false;
}

export function nextStrikeState(prev: StrikeState, now: number): {
  next: StrikeState;
  action: 'flag' | 'warn' | 'block';
  message: string;
} {
  // Reset strikes after a completed block or 1 hour of clean behavior
  const baseStrikes =
    (prev.blockedUntil > 0 && now >= prev.blockedUntil) ||
    (prev.lastStrikeAt > 0 && now - prev.lastStrikeAt > 60 * 60 * 1000)
      ? 0
      : prev.strikes;

  const strikes = baseStrikes + 1;
  if (strikes >= 3) {
    return {
      next: { strikes: 3, blockedUntil: now + BLOCK_DURATION_MS, lastStrikeAt: now },
      action: 'block',
      message:
        'Blocked (3/3): Your IP is blocked for 30 minutes due to repeated irrelevant topics. Please try again later.',
    };
  }
  if (strikes === 2) {
    return {
      next: { strikes: 2, blockedUntil: 0, lastStrikeAt: now },
      action: 'warn',
      message:
        'Warning (2/3): That is not relevant to German language learning. One more irrelevant topic will block your IP for 30 minutes.',
    };
  }
  return {
    next: { strikes: 1, blockedUntil: 0, lastStrikeAt: now },
    action: 'flag',
    message:
      'Flagged: Please enter a relevant topic about German language learning (e.g., grammar, vocabulary, or exam skills).',
  };
}
