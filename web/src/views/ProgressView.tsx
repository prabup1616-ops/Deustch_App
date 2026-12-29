import { useEffect, useState } from 'react';
import { api } from '../api';

export function ProgressView() {
  const [data, setData] = useState<Awaited<ReturnType<typeof api.progress>> | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .progress()
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : 'Could not load progress.'));
  }, []);

  if (error) return <div className="text-sm text-rose-700">{error}</div>;
  if (!data) return <div className="text-sm text-slate-500">Loading progress...</div>;

  const passing = Object.values(data.modules).filter((v) => v >= 60).length;
  const color =
    data.readiness_pct >= 75
      ? 'var(--c-status-success)'
      : data.readiness_pct >= 60
        ? 'var(--c-status-warning)'
        : 'var(--c-status-danger)';

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-extrabold">📊 Progress & Exam Readiness</h2>
        <p className="text-xs text-slate-500">
          Goethe B1 requires at least 60% in each module. Passing right now: {passing}/4.
        </p>
      </div>

      <div className="ui-card p-6 text-center" style={{ borderTop: `4px solid ${color}` }}>
        <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
          Projected B1 Readiness
        </div>
        <div className="text-5xl font-black mt-2" style={{ color }}>
          {data.readiness_pct}%
        </div>
        <p className="text-xs text-slate-600 mt-2">
          Checklist: <strong>{data.checklist.done}</strong> done ·{' '}
          <strong>{data.checklist.preparing}</strong> preparing
        </p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {(
          [
            ['📖 Lesen', data.modules.reading],
            ['✍️ Schreiben', data.modules.writing],
            ['🎧 Hören', data.modules.listening],
            ['🗣️ Sprechen', data.modules.speaking],
          ] as [string, number][]
        ).map(([label, pct]) => (
          <div key={label} className="ui-card p-4 text-center">
            <div className="text-xs font-semibold text-slate-600">{label}</div>
            <div className="text-2xl font-extrabold mt-1">{pct}%</div>
            <div
              className="text-[11px] font-bold mt-1"
              style={{ color: pct >= 60 ? 'var(--c-status-success)' : 'var(--c-text-muted)' }}
            >
              {pct >= 60 ? 'Passing' : 'Needs practice'}
            </div>
          </div>
        ))}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="ui-card p-4">
          <h3 className="text-sm font-bold mb-2">Quizzes</h3>
          <div className="text-xs space-y-1.5 text-slate-700">
            <div>
              🎯 Pronoun Quiz: <strong>{data.quizzes.pronoun_avg} / 5</strong> (
              {data.quizzes.pronoun_runs} runs)
            </div>
            <div>
              🏷️ Gender Quiz: <strong>{data.quizzes.gender_avg} / 5</strong> (
              {data.quizzes.gender_runs} runs)
            </div>
          </div>
        </div>

        <div className="ui-card p-4">
          <h3 className="text-sm font-bold mb-2">Topics by Average Score</h3>
          {data.topics.length === 0 ? (
            <p className="text-xs text-slate-500">Complete an LSRW exercise to see topic stats.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-xs">
              {data.topics.slice(0, 8).map((t) => (
                <li key={t.topic} className="flex justify-between py-1.5 gap-2">
                  <span className="truncate">{t.topic}</span>
                  <span className="font-bold shrink-0">
                    {t.mean_pct}% ({t.attempts})
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {data.recent_lsrw.length > 0 && (
        <div className="ui-card p-4">
          <h3 className="text-sm font-bold mb-2">Recent LSRW Attempts</h3>
          <ul className="divide-y divide-slate-100 text-xs">
            {data.recent_lsrw.map((r) => (
              <li key={r.id} className="flex justify-between py-2 gap-2">
                <span className="truncate">
                  <strong className="uppercase text-blue-700">{r.module}</strong> ·{' '}
                  {r.topic || 'General'}
                </span>
                <span className="shrink-0 font-semibold">
                  {r.score}/{r.total} · {String(r.created_at).slice(0, 10)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
