import { useCallback, useEffect, useMemo, useState } from 'react';
import { api, loadDataJson } from '../api';
import { FlagButton } from '../components/FlagButton';
import { ScoreboardPanel } from '../components/ScoreboardPanel';
import { TimerBar } from '../components/TimerBar';
import type { PronounQuestion, PublicUser } from '../types';

const ROUND_SIZE = 5;
const SECONDS_PER_Q = 50;

function shuffle<T>(arr: T[]): T[] {
  const out = [...arr];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

export function PronounQuizView({ user }: { user: PublicUser }) {
  const [bank, setBank] = useState<PronounQuestion[]>([]);
  const [loading, setLoading] = useState(true);
  const [caseFilter, setCaseFilter] = useState('All');
  // Master-only Telugu & Kannada; everyone else defaults to English & German only
  const [lang, setLang] = useState<'de_en' | 'te' | 'kn'>('de_en');
  const [round, setRound] = useState<PronounQuestion[]>([]);
  const [idx, setIdx] = useState(0);
  // One entry per question: chosen option index, or null (time up)
  const [answers, setAnswers] = useState<(number | null)[]>([]);
  const [done, setDone] = useState(false);
  const [timeLeft, setTimeLeft] = useState(SECONDS_PER_Q);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    loadDataJson<PronounQuestion[]>('questions_bank.json')
      .then((d) => setBank(d))
      .finally(() => setLoading(false));
  }, []);

  const cases = useMemo(() => {
    const set = new Set<string>();
    for (const q of bank) if (q.case) set.add(q.case);
    return ['All', ...Array.from(set).sort()];
  }, [bank]);

  const current = round[idx];
  const activeRound = round.length > 0 && !done;

  const advance = useCallback(
    (choiceIdx: number | null) => {
      if (!activeRound) return;
      const nextAnswers = [...answers, choiceIdx];
      setAnswers(nextAnswers);
      if (idx + 1 >= round.length) {
        const finalScore = round.reduce(
          (acc, q, i) => acc + (nextAnswers[i] === q.correct_index ? 1 : 0),
          0
        );
        setDone(true);
        api
          .saveScore(
            'pronoun',
            finalScore,
            round.length,
            caseFilter === 'All' ? 'Mixed Cases' : caseFilter
          )
          .then(() => setRefreshKey((k) => k + 1))
          .catch(() => {});
      } else {
        setIdx((i) => i + 1);
        setTimeLeft(SECONDS_PER_Q);
      }
    },
    [activeRound, answers, idx, round, caseFilter]
  );

  // Per-question countdown; auto-advances with null on timeout
  useEffect(() => {
    if (!activeRound) return;
    if (timeLeft <= 0) {
      advance(null);
      return;
    }
    const id = window.setTimeout(() => setTimeLeft((t) => t - 1), 1000);
    return () => window.clearTimeout(id);
  }, [activeRound, timeLeft, advance]);

  function startRound() {
    const pool =
      caseFilter === 'All' ? bank : bank.filter((q) => (q.case || '') === caseFilter);
    setRound(shuffle(pool).slice(0, ROUND_SIZE));
    setIdx(0);
    setAnswers([]);
    setDone(false);
    setTimeLeft(SECONDS_PER_Q);
  }

  if (loading) return <p className="text-sm text-slate-500">Loading quiz bank...</p>;

  const finalScore = done
    ? round.reduce((acc, q, i) => acc + (answers[i] === q.correct_index ? 1 : 0), 0)
    : 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-slate-900">🎯 Pronoun Quiz</h2>
          <p className="text-xs text-slate-500">{bank.length} German B1 Possessivartikel questions</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={caseFilter}
            onChange={(e) => setCaseFilter(e.target.value)}
            aria-label="Filter by case"
            className="rounded-xl px-4 py-2 text-xs font-extrabold shadow-sm"
            style={{
              backgroundColor: 'var(--c-modules-pronounSoft)',
              border: '2px solid var(--c-modules-pronoun)',
              color: 'var(--c-modules-pronoun)',
            }}
          >
            {cases.map((c) => (
              <option key={c} value={c}>
                Case: {c}
              </option>
            ))}
          </select>

          {user.is_master && (
            <select
              value={lang}
              onChange={(e) => setLang(e.target.value as 'de_en' | 'te' | 'kn')}
              aria-label="Prompt language"
              className="rounded-xl px-4 py-2 text-xs font-extrabold shadow-sm"
              style={{
                backgroundColor: 'var(--c-modules-quizzesSoft)',
                border: '2px solid var(--c-modules-quizzes)',
                color: 'var(--c-text-primary)',
              }}
            >
              <option value="de_en">English / German</option>
              <option value="te">Telugu</option>
              <option value="kn">Kannada</option>
            </select>
          )}
        </div>
      </div>

      {round.length === 0 ? (
        <div className="ui-card p-6 text-center">
          <p className="text-sm text-slate-600 mb-4">
            {ROUND_SIZE} questions · {SECONDS_PER_Q}s per question
          </p>
          <button
            type="button"
            onClick={startRound}
            className="btn-primary px-6 py-2.5 text-sm cursor-pointer"
          >
            Start Pronoun Quiz
          </button>
        </div>
      ) : done ? (
        <div className="ui-card p-5 space-y-4">
          <div className="text-center pb-3 border-b border-slate-100">
            <div className="text-4xl mb-1">{finalScore === round.length ? '🏆' : '🎉'}</div>
            <h3 className="text-2xl font-extrabold text-slate-900">
              {finalScore} / {round.length}
            </h3>
            <p className="text-xs text-slate-500 mt-1 mb-3">
              Score saved automatically. Review all answers below:
            </p>
            <button
              type="button"
              onClick={startRound}
              className="btn-primary px-6 py-2 text-sm cursor-pointer"
            >
              Play Again
            </button>
          </div>

          <ul className="space-y-3">
            {round.map((q, i) => {
              const userIdx = answers[i];
              const ok = userIdx === q.correct_index;
              return (
                <li
                  key={`${q.id}-${i}`}
                  className={`rounded-xl border p-3.5 text-xs space-y-1.5 ${
                    ok ? 'border-emerald-300 bg-emerald-50/70' : 'border-rose-200 bg-rose-50/70'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">
                      {i + 1}. {q.topic}
                    </span>
                    <span className={`font-bold ${ok ? 'text-emerald-700' : 'text-rose-700'}`}>
                      {ok ? '✓ Correct' : userIdx === null ? '⏱ Time up' : '✗ Incorrect'}
                    </span>
                  </div>
                  {!ok && userIdx !== null && (
                    <p className="text-rose-800">
                      <strong>Your answer:</strong> {q.options[userIdx]}
                    </p>
                  )}
                  <p className="text-emerald-900">
                    <strong>Correct:</strong> {q.options[q.correct_index]}
                  </p>
                  <p className="text-slate-600">{q.explanation}</p>
                  <FlagButton module="pronoun" topic={q.topic} preview={q.target_de} />
                </li>
              );
            })}
          </ul>
        </div>
      ) : (
        current && (
          <div className="ui-card p-5 space-y-4">
            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-600">
                Question {idx + 1} / {round.length} · {current.topic}
              </div>
              <TimerBar secondsLeft={timeLeft} totalSeconds={SECONDS_PER_Q} />
            </div>

            <div className="rounded-xl bg-slate-50 border border-slate-200 p-4">
              {user.is_master && lang === 'te' && current.prompt_te ? (
                <p className="text-base font-semibold text-slate-900">{current.prompt_te}</p>
              ) : user.is_master && lang === 'kn' && current.prompt_kn ? (
                <p className="text-base font-semibold text-slate-900">{current.prompt_kn}</p>
              ) : (
                <p className="text-sm font-semibold text-slate-800">
                  Choose the grammatically correct German sentence
                  {current.b1_verb ? ` (verb: ${current.b1_verb})` : ''}
                  {current.gender ? ` · ${current.gender}` : ''}.
                </p>
              )}
            </div>

            <div className="grid gap-2.5">
              {current.options.map((opt, i) => (
                <button
                  key={opt}
                  type="button"
                  onClick={() => advance(i)}
                  className="w-full rounded-xl border border-slate-300 bg-white p-3.5 text-left text-sm text-slate-900 hover:border-blue-500 hover:bg-blue-50 transition cursor-pointer active:scale-[0.99]"
                >
                  {opt}
                </button>
              ))}
            </div>
          </div>
        )
      )}

      <ScoreboardPanel category="pronoun" refreshKey={refreshKey} />
    </div>
  );
}
