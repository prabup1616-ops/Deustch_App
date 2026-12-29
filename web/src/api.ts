import type { LeaderboardRow, PublicUser, QuotaStatus, RecentScore } from './types';

async function jsonReq<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error((data as { error?: string }).error || `Request failed (${res.status})`);
  }
  return data as T;
}

export const api = {
  me: () => jsonReq<{ user: PublicUser | null; quota?: QuotaStatus }>('/api/auth/me'),
  login: (username: string, password: string) =>
    jsonReq<{ user: PublicUser; quota: QuotaStatus }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  register: (payload: {
    username: string;
    password: string;
    confirmPassword: string;
    email?: string;
    batchCode?: string;
    avatar?: string;
  }) =>
    jsonReq<{ user: PublicUser; quota: QuotaStatus }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  logout: () => jsonReq<{ ok: boolean }>('/api/auth/logout', { method: 'POST' }),
  getChecklist: () => jsonReq<{ items: Record<string, string> }>('/api/checklist'),
  saveChecklist: (topic_id: string, status: 'todo' | 'preparing' | 'done') =>
    jsonReq<{ ok: boolean }>('/api/checklist', {
      method: 'POST',
      body: JSON.stringify({ topic_id, status }),
    }),
  getScores: (category: 'pronoun' | 'gender') =>
    jsonReq<{ leaderboard: LeaderboardRow[]; recent: RecentScore[] }>(
      `/api/scores?category=${category}`
    ),
  saveScore: (category: 'pronoun' | 'gender', score: number, total: number, topics: string) =>
    jsonReq<{ ok: boolean }>('/api/scores', {
      method: 'POST',
      body: JSON.stringify({ category, score, total, topics }),
    }),
  flagQuestion: (module: string, topic: string, question_preview: string, note: string) =>
    jsonReq<{ ok: boolean }>('/api/flag', {
      method: 'POST',
      body: JSON.stringify({ module, topic, question_preview, note }),
    }),
  quotaTick: (seconds: number) =>
    jsonReq<QuotaStatus>('/api/quota/tick', {
      method: 'POST',
      body: JSON.stringify({ seconds }),
    }),
  liveFriendMeta: () =>
    jsonReq<{
      personas: Array<{
        id: string;
        name: string;
        city: string;
        avatar: string;
        tagline: string;
        accent: string;
      }>;
      levels: Record<string, { label: string; instruction: string }>;
      scenarios: Array<{ id: string; label: string }>;
    }>('/api/live-friend/meta'),
  liveFriendToken: (payload: {
    personaId: string;
    level: string;
    scenarioId: string;
    gentleCorrections: boolean;
    customTopic: string;
    apiKey?: string;
  }) =>
    jsonReq<Record<string, unknown>>('/api/live-friend/token', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};

// Module-level cache for static JSON banks so switches are truly 0ms
const dataCache = new Map<string, Promise<unknown>>();
export function loadDataJson<T>(file: string): Promise<T> {
  if (!dataCache.has(file)) {
    dataCache.set(
      file,
      fetch(`/data/${file}`).then((r) => {
        if (!r.ok) throw new Error(`Could not load ${file}`);
        return r.json();
      })
    );
  }
  return dataCache.get(file) as Promise<T>;
}
