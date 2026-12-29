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
  // Phase 2: LSRW
  lsrwTopics: () =>
    jsonReq<{ topics: string[]; cached: Record<string, string[]> }>('/api/lsrw/topics'),
  addLsrwTopic: (topic: string) =>
    jsonReq<{ ok: boolean; topic: string }>('/api/lsrw/topics', {
      method: 'POST',
      body: JSON.stringify({ topic }),
    }),
  removeLsrwTopic: (topic: string) =>
    jsonReq<{ ok: boolean }>(`/api/lsrw/topics?topic=${encodeURIComponent(topic)}`, {
      method: 'DELETE',
    }),
  generateLsrw: (payload: {
    module: 'reading' | 'writing' | 'listening_easy' | 'listening_real' | 'speaking';
    topics: string[];
    force?: boolean;
    apiKey?: string;
  }) =>
    jsonReq<{ data: unknown; cached: boolean }>('/api/lsrw/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  evaluateWriting: (payload: {
    promptData: unknown;
    userText: string;
    topics: string[];
    apiKey?: string;
  }) =>
    jsonReq<{ feedback: string; score: number; total: number }>('/api/lsrw/evaluate-writing', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  evaluateSpeaking: (payload: {
    topic: string;
    grammarFocus: string;
    typedText?: string;
    audioBase64?: string;
    audioMime?: string;
    apiKey?: string;
  }) =>
    jsonReq<{ feedback: string; score: number; total: number }>('/api/lsrw/evaluate-speaking', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  lsrwSubmissions: (mod?: string) =>
    jsonReq<{
      items: Array<{
        id: number;
        module: string;
        topic: string;
        score: number;
        total: number;
        feedback: string;
        user_submission: string;
        created_at: string;
      }>;
    }>(mod ? `/api/lsrw/submissions?module=${encodeURIComponent(mod)}` : '/api/lsrw/submissions'),
  saveLsrwSubmission: (payload: {
    module: string;
    topic: string;
    score: number;
    total: number;
    userSubmission?: string;
    feedback?: string;
  }) =>
    jsonReq<{ ok: boolean }>('/api/lsrw/submissions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  // Phase 2: Progress
  progress: () =>
    jsonReq<{
      readiness_pct: number;
      modules: { reading: number; writing: number; listening: number; speaking: number };
      topics: Array<{ topic: string; attempts: number; mean_pct: number; last_at: string }>;
      quizzes: { pronoun_avg: number; pronoun_runs: number; gender_avg: number; gender_runs: number };
      checklist: { done: number; preparing: number };
      recent_lsrw: Array<{ id: number; module: string; topic: string; score: number; total: number; created_at: string }>;
    }>('/api/progress'),
  // Phase 2: Tutor
  tutorBatches: () =>
    jsonReq<{
      batches: Array<{
        batch_code: string;
        batch_name: string;
        tutor_id: string;
        assigned_topic: string;
        assigned_note: string;
      }>;
    }>('/api/tutor/batches'),
  tutorCreateBatch: (batchName: string, batchCode?: string) =>
    jsonReq<{ ok: boolean; batch_code: string; batch_name: string }>('/api/tutor/batches', {
      method: 'POST',
      body: JSON.stringify({ batchName, batchCode }),
    }),
  tutorAssignTopic: (batchCode: string, topic: string, note: string) =>
    jsonReq<{ ok: boolean }>('/api/tutor/assign', {
      method: 'POST',
      body: JSON.stringify({ batchCode, topic, note }),
    }),
  tutorProgress: (code: string) =>
    jsonReq<{
      rows: Array<{
        player_id: string;
        display_name: string;
        avatar: string;
        topics_done: number;
        topics_preparing: number;
        lsrw_attempts: number;
        quiz_attempts: number;
        quiz_avg: number;
      }>;
    }>(`/api/tutor/progress/${encodeURIComponent(code)}`),
  tutorFlags: () =>
    jsonReq<{
      flags: Array<{
        id: number;
        player_id: string;
        module: string;
        topic: string;
        question_preview: string;
        note: string;
        created_at: string;
      }>;
    }>('/api/tutor/flags'),
  tutorResolveFlag: (id: number, status: 'resolved' | 'dismissed') =>
    jsonReq<{ ok: boolean }>(`/api/tutor/flags/${id}`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    }),
  // Phase 2: Master
  masterAccounts: () =>
    jsonReq<{
      accounts: Array<{
        player_id: string;
        username: string;
        display_name: string;
        email: string;
        avatar: string;
        role: string;
        created_at: string;
      }>;
    }>('/api/master/accounts'),
  masterSetRole: (playerId: string, role: string) =>
    jsonReq<{ ok: boolean }>('/api/master/role', {
      method: 'POST',
      body: JSON.stringify({ playerId, role }),
    }),
  masterResetPassword: (playerId: string, newPassword: string) =>
    jsonReq<{ ok: boolean }>('/api/master/password', {
      method: 'POST',
      body: JSON.stringify({ playerId, newPassword }),
    }),
  masterDeleteAccount: (playerId: string) =>
    jsonReq<{ ok: boolean }>(`/api/master/account/${encodeURIComponent(playerId)}`, {
      method: 'DELETE',
    }),
  masterIps: () =>
    jsonReq<{
      rows: Array<{ ip_address: string; usage_date: string; seconds_used: number }>;
      limit_seconds: number;
    }>('/api/master/ips'),
  masterResetIp: (ip?: string) =>
    jsonReq<{ ok: boolean }>('/api/master/ips/reset', {
      method: 'POST',
      body: JSON.stringify({ ip: ip || '' }),
    }),
  masterClearScores: (playerId: string) =>
    jsonReq<{ ok: boolean }>('/api/master/clear-scores', {
      method: 'POST',
      body: JSON.stringify({ playerId }),
    }),
  masterClearLsrw: (playerId: string) =>
    jsonReq<{ ok: boolean }>('/api/master/clear-lsrw', {
      method: 'POST',
      body: JSON.stringify({ playerId }),
    }),
  masterClearCache: () =>
    jsonReq<{ ok: boolean }>('/api/master/clear-cache', { method: 'POST' }),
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
