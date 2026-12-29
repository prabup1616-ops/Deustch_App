import { useEffect, useMemo, useState } from 'react';
import { api, loadDataJson } from '../api';
import { FlagButton } from '../components/FlagButton';
import { ScoreboardPanel } from '../components/ScoreboardPanel';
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
  const [picked, setPicked] = useState<number | null>(null);
  const [score, setScore] = useState(0);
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

  useEffect(() => {
    if (!activeRound || picked !== null) return;
    const id = window.setInterval(() => {
      setTimeLeft((t) => {
        if (t <= 1) {
          setPicked(-1);
          return 0;
        }
        return t - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [activeRound, picked, idx]);

  function startRound() {
    const pool =
      caseFilter === 'All' ? bank : bank.filter((q) => (q.case || '') === caseFilter);
    setRound(shuffle(pool).slice(0, ROUND_SIZE));
    setIdx(0);
    setPicked(null);
    setScore(0);
    setDone(false);
    setTimeLeft(SECONDS_PER_Q);
  }

  function chooseOption(optIdx: number) {
    if (picked !== null || !current) return;
    setPicked(optIdx);
    if (optIdx === current.correct_index) setScore((s) => s + 1);
  }

  function next() {
    if (idx + 1 >= round.length) {
      setDone(true);
      api
        .saveScore('pronoun', score, round.length, caseFilter === 'All' ? 'Mixed Cases' : caseFilter)
        .then(() => setRefreshKey((k) => k + 1))
        .catch(() => {});
    } else {
      setIdx((i) => i + 1);
      setPicked(null);
      setTimeLeft(SECONDS_PER_Q);
    }
  }

  if (loading) return <p className="text-sm text-slate-500">Loading quiz bank...</p>;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-slate-900">🎯 Pronoun Quiz</h2>
          <p className="text-xs text-slate-500">{bank.length} Goethe B1 Possessivartikel questions</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={caseFilter}
            onChange={(e) => setCaseFilter(e.target.value)}
            aria-label="Filter by case"
            className="rounded-lg px-3 py-1.5 text-xs font-semibold"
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
              className="rounded-lg px-3 py-1.5 text-xs font-semibold"
            >
              <option value="de_en">English / German</option>
              <option value="te">Telugu</option>
              <option value="kn">Kannada</option>
            </select>
          )}
        </div>
      </div>

      {round.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 text-center">
          <p className="text-sm text-slate-600 mb-4">
            {ROUND_SIZE} questions · {SECONDS_PER_Q}s timer each · instant feedback
          </p>
          <button
            type="button"
            onClick={startRound}
            className="rounded-xl bg-blue-600 px-6 py-2.5 text-sm font-bold text-white hover:bg-blue-700 cursor-pointer"
          >
            Start Pronoun Quiz
          </button>
        </div>
      ) : done ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 text-center">
          <div className="text-4xl mb-2">{score === round.length ? '🏆' : '🎉'}</div>
          <h3 className="text-2xl font-extrabold text-slate-900">
            {score} / {round.length}
          </h3>
          <p className="text-xs text-slate-500 mt-1 mb-4">Score saved automatically.</p>
          <button
            type="button"
            onClick={startRound}
            className="rounded-xl bg-blue-600 px-6 py-2.5 text-sm font-bold text-white hover:bg-blue-700 cursor-pointer"
          >
            Play Again
          </button>
        </div>
      ) : (
        current && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-600">
              <span>
                Question {idx + 1} / {round.length} · {current.topic}
              </span>
              <span className={timeLeft <= 10 ? 'text-rose-600 font-bold' : 'text-slate-700'}>
                ⏱ {timeLeft}s
              </span>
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
              {current.options.map((opt, i) => {
                const isCorrect = i === current.correct_index;
                const isChosen = picked === i;
                let cls = 'border-slate-300 bg-white text-slate-900 hover:border-blue-400';
                if (picked !== null) {
                  if (isCorrect) cls = 'border-emerald-500 bg-emerald-50 text-emerald-900 font-semibold';
                  else if (isChosen) cls = 'border-rose-500 bg-rose-50 text-rose-900';
                  else cls = 'border-slate-200 bg-slate-50 text-slate-500';
                }
                return (
                  <button
                    key={opt}
                    type="button"
                    disabled={picked !== null}
                    onClick={() => chooseOption(i)}
                    className={`w-full rounded-xl border p-3.5 text-left text-sm transition cursor-pointer disabled:cursor-default ${cls}`}
                  >
                    {opt}
                  </button>
                );
              })}
            </div>

            {picked !== null && (
              <div className="space-y-3">
                <div
                  className={`rounded-xl border px-4 py-3 text-xs ${
                    picked === current.correct_index
                      ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                      : 'border-amber-200 bg-amber-50 text-amber-900'
                  }`}
                >
                  <strong>
                    {picked === current.correct_index
                      ? 'Correct!'
                      : picked === -1
                        ? "Time's up."
                        : 'Not quite.'}
                  </strong>{' '}
                  {current.explanation}
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <FlagButton
                    module="pronoun"
                    topic={current.topic}
                    preview={current.target_de}
                  />
                  <button
                    type="button"
                    onClick={next}
                    className="rounded-xl bg-blue-600 px-5 py-2 text-sm font-bold text-white hover:bg-blue-700 cursor-pointer"
                  >
                    {idx + 1 >= round.length ? 'Finish Round' : 'Next →'}
                  </button>
                </div>
              </div>
            )}
          </div>
        )
      )}

      <ScoreboardPanel category="pronoun" refreshKey={refreshKey} />
    </div>
  );
}
