import { useEffect, useState } from 'react';
import { api } from '../api';
import type { LeaderboardRow, RecentScore } from '../types';

export function ScoreboardPanel({
  category,
  refreshKey,
}: {
  category: 'pronoun' | 'gender';
  refreshKey: number;
}) {
  const [lb, setLb] = useState<LeaderboardRow[]>([]);
  const [recent, setRecent] = useState<RecentScore[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    api
      .getScores(category)
      .then((res) => {
        if (!alive) return;
        setLb(res.leaderboard);
        setRecent(res.recent);
      })
      .catch(() => {})
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [category, refreshKey]);

  return (
    <div className="mt-6 grid gap-4 md:grid-cols-2">
      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <h3 className="text-sm font-bold text-slate-900 mb-3">Leaderboard</h3>
        {loading ? (
          <p className="text-xs text-slate-500">Loading...</p>
        ) : lb.length === 0 ? (
          <p className="text-xs text-slate-500">No attempts yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-1.5 pr-2">#</th>
                  <th className="py-1.5 pr-2">Learner</th>
                  <th className="py-1.5 pr-2 text-right">Avg</th>
                  <th className="py-1.5 pr-2 text-right">Best</th>
                  <th className="py-1.5 text-right">Runs</th>
                </tr>
              </thead>
              <tbody>
                {lb.map((r, i) => (
                  <tr key={r.player_id} className="border-b border-slate-100 last:border-0">
                    <td className="py-1.5 pr-2 font-semibold text-slate-500">{i + 1}</td>
                    <td className="py-1.5 pr-2 font-medium text-slate-800">
                      <span className="mr-1">{r.avatar}</span>
                      {r.name}
                    </td>
                    <td className="py-1.5 pr-2 text-right font-semibold text-blue-700">
                      {r.avg_score}
                    </td>
                    <td className="py-1.5 pr-2 text-right">{r.best_score}</td>
                    <td className="py-1.5 text-right text-slate-500">{r.attempts}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <h3 className="text-sm font-bold text-slate-900 mb-3">Your Recent Attempts</h3>
        {loading ? (
          <p className="text-xs text-slate-500">Loading...</p>
        ) : recent.length === 0 ? (
          <p className="text-xs text-slate-500">Complete a round to save your first score.</p>
        ) : (
          <ul className="divide-y divide-slate-100 text-xs">
            {recent.map((r) => (
              <li key={r.id} className="flex items-center justify-between py-2 gap-2">
                <div className="truncate text-slate-600">
                  <span className="font-semibold text-slate-900">
                    {r.score}/{r.total}
                  </span>{' '}
                  {r.topics && <span className="text-slate-500">· {r.topics}</span>}
                </div>
                <span className="shrink-0 text-slate-400">{r.date}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
