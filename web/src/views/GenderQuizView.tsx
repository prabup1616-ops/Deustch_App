import { useEffect, useState } from 'react';
import { api, loadDataJson } from '../api';
import { FlagButton } from '../components/FlagButton';
import { ScoreboardPanel } from '../components/ScoreboardPanel';
import type { GenderQuestion, PublicUser } from '../types';

const ROUND_SIZE = 5;
const SECONDS_PER_Q = 50;
const ARTICLES: ('der' | 'die' | 'das')[] = ['der', 'die', 'das'];
const ARTICLE_STYLE: Record<'der' | 'die' | 'das', string> = {
  der: 'border-blue-300 bg-blue-50 text-blue-900 hover:border-blue-500',
  die: 'border-pink-300 bg-pink-50 text-pink-900 hover:border-pink-500',
  das: 'border-emerald-300 bg-emerald-50 text-emerald-900 hover:border-emerald-500',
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
  const [picked, setPicked] = useState<string | null>(null);
  const [score, setScore] = useState(0);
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

  useEffect(() => {
    if (!activeRound || picked !== null) return;
    const id = window.setInterval(() => {
      setTimeLeft((t) => {
        if (t <= 1) {
          setPicked('timeout');
          return 0;
        }
        return t - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [activeRound, picked, idx]);

  function startRound() {
    setRound(shuffle(bank).slice(0, ROUND_SIZE));
    setIdx(0);
    setPicked(null);
    setScore(0);
    setDone(false);
    setTimeLeft(SECONDS_PER_Q);
  }

  function pick(article: 'der' | 'die' | 'das') {
    if (picked !== null || !current) return;
    setPicked(article);
    if (article === current.article) setScore((s) => s + 1);
  }

  function next() {
    if (idx + 1 >= round.length) {
      setDone(true);
      api
        .saveScore('gender', score, round.length, 'Artikel (der/die/das)')
        .then(() => setRefreshKey((k) => k + 1))
        .catch(() => {});
    } else {
      setIdx((i) => i + 1);
      setPicked(null);
      setTimeLeft(SECONDS_PER_Q);
    }
  }

  if (loading) return <p className="text-sm text-slate-500">Loading noun bank...</p>;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-slate-900">🏷️ Gender Quiz (Artikel)</h2>
          <p className="text-xs text-slate-500">{bank.length} Goethe B1 nouns</p>
        </div>

        {user.is_master && (
          <select
            value={lang}
            onChange={(e) => setLang(e.target.value as 'en' | 'te' | 'kn')}
            aria-label="Meaning language"
            className="rounded-lg px-3 py-1.5 text-xs font-semibold"
          >
            <option value="en">English</option>
            <option value="te">Telugu</option>
            <option value="kn">Kannada</option>
          </select>
        )}
      </div>

      {round.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 text-center">
          <p className="text-sm text-slate-600 mb-4">
            Pick <strong>der</strong>, <strong>die</strong>, or <strong>das</strong> for {ROUND_SIZE}{' '}
            nouns ({SECONDS_PER_Q}s timer each).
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
        <div className="rounded-2xl border border-slate-200 bg-white p-6 text-center">
          <div className="text-4xl mb-2">{score === round.length ? '🏆' : '🎉'}</div>
          <h3 className="text-2xl font-extrabold text-slate-900">
            {score} / {round.length}
          </h3>
          <p className="text-xs text-slate-500 mt-1 mb-4">Score saved automatically.</p>
          <button
            type="button"
            onClick={startRound}
            className="rounded-xl bg-emerald-600 px-6 py-2.5 text-sm font-bold text-white hover:bg-emerald-700 cursor-pointer"
          >
            Play Again
          </button>
        </div>
      ) : (
        current && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-5">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-600">
              <span>
                Noun {idx + 1} / {round.length}
              </span>
              <span className={timeLeft <= 10 ? 'text-rose-600 font-bold' : 'text-slate-700'}>
                ⏱ {timeLeft}s
              </span>
            </div>

            <div className="text-center py-3">
              <div className="text-3xl sm:text-4xl font-extrabold text-slate-900">
                {picked ? `${current.article} ` : '___ '}
                {current.noun}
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
              {ARTICLES.map((art) => {
                let cls = ARTICLE_STYLE[art];
                if (picked !== null) {
                  if (art === current.article) {
                    cls = 'border-emerald-600 bg-emerald-600 text-white';
                  } else if (art === picked) {
                    cls = 'border-rose-500 bg-rose-100 text-rose-800';
                  } else {
                    cls = 'border-slate-200 bg-slate-50 text-slate-400';
                  }
                }
                return (
                  <button
                    key={art}
                    type="button"
                    disabled={picked !== null}
                    onClick={() => pick(art)}
                    className={`rounded-xl border-2 py-4 text-lg font-extrabold transition cursor-pointer disabled:cursor-default ${cls}`}
                  >
                    {art}
                  </button>
                );
              })}
            </div>

            {picked !== null && (
              <div className="space-y-3">
                <div className="rounded-xl bg-slate-50 border border-slate-200 px-4 py-3 text-xs text-slate-800">
                  <strong>
                    {picked === current.article
                      ? 'Correct!'
                      : `Correct article: ${current.article}`}
                  </strong>{' '}
                  — <em>{current.example_de}</em>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <FlagButton
                    module="gender"
                    topic={current.topic}
                    preview={`${current.article} ${current.noun} (${current.plural})`}
                  />
                  <button
                    type="button"
                    onClick={next}
                    className="rounded-xl bg-emerald-600 px-5 py-2 text-sm font-bold text-white hover:bg-emerald-700 cursor-pointer"
                  >
                    {idx + 1 >= round.length ? 'Finish Round' : 'Next →'}
                  </button>
                </div>
              </div>
            )}
          </div>
        )
      )}

      <ScoreboardPanel category="gender" refreshKey={refreshKey} />
    </div>
  );
}
