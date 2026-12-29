export type ViewId =
  | 'home'
  | 'live_friend'
  | 'lsrw'
  | 'quizzes'
  | 'pronoun_quiz'
  | 'gender_quiz'
  | 'checklist'
  | 'chart'
  | 'progress'
  | 'tutor'
  | 'master';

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

export interface QuotaStatus {
  ip: string;
  seconds_used: number;
  seconds_remaining: number;
  limit_exceeded: boolean;
  unlimited: boolean;
}

export interface PronounQuestion {
  id: number;
  topic: string;
  prompt_te?: string;
  prompt_kn?: string;
  target_de: string;
  options: string[];
  correct_index: number;
  explanation: string;
  case?: string;
  gender?: string;
  b1_verb?: string;
}

export interface GenderQuestion {
  id: number;
  noun: string;
  article: 'der' | 'die' | 'das';
  plural: string;
  meaning_en: string;
  meaning_te?: string;
  meaning_kn?: string;
  example_de: string;
  topic: string;
  hint: string;
}

export interface SyllabusTopic {
  id: string;
  label: string;
  lsrw_topic?: string;
}

export interface SyllabusCategory {
  id: string;
  title: string;
  topics: SyllabusTopic[];
}

export interface SyllabusPart {
  id: string;
  title: string;
  categories: SyllabusCategory[];
}

export interface SyllabusData {
  sources: { label: string; url: string }[];
  parts: SyllabusPart[];
}

export interface LeaderboardRow {
  player_id: string;
  name: string;
  avatar: string;
  attempts: number;
  avg_score: number;
  best_score: number;
  perfects: number;
}

export interface RecentScore {
  id: number;
  score: number;
  total: number;
  topics: string;
  date: string;
}

export interface LiveFriendPersona {
  id: string;
  name: string;
  city: string;
  avatar: string;
  tagline: string;
  accent: string;
}
