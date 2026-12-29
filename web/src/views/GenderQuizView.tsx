import { useCallback, useEffect, useState } from 'react';
import { api, loadDataJson } from '../api';
import { FlagButton } from '../components/FlagButton';
import { ScoreboardPanel } from '../components/ScoreboardPanel';
import { TimerBar } from '../components/TimerBar';
import type { GenderQuestion, PublicUser } from '../types';

const ROUND_SIZE = 5;
const SECONDS_PER_Q = 50;
const ARTICLES: ('der' | 'die' | 'das')[] = ['der', 'die', 'das'];
const ARTICLE_STYLE: Record<'der' | 'die' | 'das', string> = {
  der: 'art-der hover:brightness-95',
  die: 'art-die hover:brightness-95',
  das: 'art-das hover:brightness-95',
};

function shuffle<T>(arr: T[]): T[] {
  const out = [...arr];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

export function GenderQuizView({ user }: { user: PublicUser }) {
  const [bank, setBank] = useState<GenderQuestion[]>([]);
  const [loading, setLoading] = useState(true);
  const [lang, setLang] = useState<'en' | 'te' | 'kn'>('en');
  const [round, setRound] = useState<GenderQuestion[]>([]);
  const [idx, setIdx] = useState(0);
  // One entry per question: 'der' | 'die' | 'das' | null (time up)
  const [answers, setAnswers] = useState<(string | null)[]>([]);
  const [done, setDone] = useState(false);
  const [timeLeft, setTimeLeft] = useState(SECONDS_PER_Q);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    loadDataJson<GenderQuestion[]>('gender_questions_bank.json')
      .then((d) => setBank(d))
      .finally(() => setLoading(false));
  }, []);

  const current = round[idx];
  const activeRound = round.length > 0 && !done;

  const advance = useCallback(
    (choice: string | null) => {
      if (!activeRound) return;
      const nextAnswers = [...answers, choice];
      setAnswers(nextAnswers);
      if (idx + 1 >= round.length) {
        const finalScore = round.reduce(
          (acc, q, i) => acc + (nextAnswers[i] === q.article ? 1 : 0),
          0
        );
        setDone(true);
        api
          .saveScore('gender', finalScore, round.length, 'Artikel (der/die/das)')
          .then(() => setRefreshKey((k) => k + 1))
          .catch(() => {});
      } else {
        setIdx((i) => i + 1);
        setTimeLeft(SECONDS_PER_Q);
      }
    },
    [activeRound, answers, idx, round]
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
    setRound(shuffle(bank).slice(0, ROUND_SIZE));
    setIdx(0);
    setAnswers([]);
    setDone(false);
    setTimeLeft(SECONDS_PER_Q);
  }

  if (loading) return <p className="text-sm text-slate-500">Loading noun bank...</p>;

  const finalScore = done
    ? round.reduce((acc, q, i) => acc + (answers[i] === q.article ? 1 : 0), 0)
    : 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-slate-900">🏷️ Gender Quiz (Artikel)</h2>
          <p className="text-xs text-slate-500">{bank.length} German B1 nouns</p>
        </div>

        {user.is_master && (
          <select
            value={lang}
            onChange={(e) => setLang(e.target.value as 'en' | 'te' | 'kn')}
            aria-label="Meaning language"
            className="rounded-xl px-4 py-2 text-xs font-extrabold shadow-sm"
            style={{
              backgroundColor: 'var(--c-modules-quizzesSoft)',
              border: '2px solid var(--c-modules-quizzes)',
              color: 'var(--c-text-primary)',
            }}
          >
            <option value="en">English</option>
            <option value="te">Telugu</option>
            <option value="kn">Kannada</option>
          </select>
        )}
      </div>

      {round.length === 0 ? (
        <div className="ui-card p-6 text-center">
          <p className="text-sm text-slate-600 mb-4">
            Pick <strong>der</strong>, <strong>die</strong>, or <strong>das</strong> for {ROUND_SIZE}{' '}
            nouns · {SECONDS_PER_Q}s per question
          </p>
          <button
            type="button"
            onClick={startRound}
            className="rounded-xl bg-emerald-600 px-6 py-2.5 text-sm font-bold text-white hover:bg-emerald-700 cursor-pointer"
          >
            Start Gender Quiz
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
              className="rounded-xl bg-emerald-600 px-6 py-2 text-sm font-bold text-white hover:bg-emerald-700 cursor-pointer"
            >
              Play Again
            </button>
          </div>

          <ul className="space-y-3">
            {round.map((q, i) => {
              const userChoice = answers[i];
              const ok = userChoice === q.article;
              return (
                <li
                  key={`${q.id}-${i}`}
                  className={`rounded-xl border p-3.5 text-xs space-y-1.5 ${
                    ok ? 'border-emerald-300 bg-emerald-50/70' : 'border-rose-200 bg-rose-50/70'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-extrabold text-slate-900">
                      {i + 1}. {q.article} {q.noun}{' '}
                      <span className="font-normal text-slate-500">({q.plural})</span>
                    </span>
                    <span className={`font-bold ${ok ? 'text-emerald-700' : 'text-rose-700'}`}>
                      {ok
                        ? '✓ Correct'
                        : userChoice === null
                          ? `⏱ Time up · Answer: ${q.article}`
                          : `✗ You picked: ${userChoice} · Answer: ${q.article}`}
                    </span>
                  </div>
                  <p className="text-slate-700">
                    {user.is_master && lang === 'te' && q.meaning_te
                      ? q.meaning_te
                      : user.is_master && lang === 'kn' && q.meaning_kn
                        ? q.meaning_kn
                        : q.meaning_en}{' '}
                    — <em>{q.example_de}</em>
                  </p>
                  <FlagButton
                    module="gender"
                    topic={q.topic}
                    preview={`${q.article} ${q.noun} (${q.plural})`}
                  />
                </li>
              );
            })}
          </ul>
        </div>
      ) : (
        current && (
          <div className="ui-card p-5 space-y-5">
            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-600">
                Noun {idx + 1} / {round.length}
              </div>
              <TimerBar secondsLeft={timeLeft} totalSeconds={SECONDS_PER_Q} />
            </div>

            <div className="text-center py-3">
              <div className="text-3xl sm:text-4xl font-extrabold text-slate-900">
                ___ {current.noun}
              </div>
              <p className="text-sm text-slate-600 mt-2">
                {user.is_master && lang === 'te' && current.meaning_te
                  ? current.meaning_te
                  : user.is_master && lang === 'kn' && current.meaning_kn
                    ? current.meaning_kn
                    : current.meaning_en}
              </p>
              <p className="text-xs text-slate-400 mt-1">Plural: {current.plural}</p>
            </div>

            <div className="grid grid-cols-3 gap-3">
              {ARTICLES.map((art) => (
                <button
                  key={art}
                  type="button"
                  onClick={() => advance(art)}
                  className={`rounded-xl border-2 py-4 text-lg font-extrabold transition cursor-pointer active:scale-95 ${ARTICLE_STYLE[art]}`}
                >
                  {art}
                </button>
              ))}
            </div>
          </div>
        )
      )}

      <ScoreboardPanel category="gender" refreshKey={refreshKey} />
    </div>
  );
}
