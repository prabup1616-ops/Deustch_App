import { useEffect, useMemo, useState } from 'react';
import { api, loadDataJson } from '../api';
import type { PublicUser, SyllabusData } from '../types';

type Status = 'todo' | 'preparing' | 'done';
const NEXT_STATUS: Record<Status, Status> = {
  todo: 'preparing',
  preparing: 'done',
  done: 'todo',
};
const BADGE_STYLE: Record<Status, string> = {
  todo: 'bg-slate-100 text-slate-600 border-slate-200',
  preparing: 'bg-amber-50 text-amber-800 border-amber-300',
  done: 'bg-emerald-50 text-emerald-800 border-emerald-300',
};
const BADGE_LABEL: Record<Status, string> = {
  todo: 'To Do',
  preparing: 'Preparing',
  done: 'Done',
};

export function ChecklistView({ user }: { user: PublicUser }) {
  const storageKey = `b1_checklist_${user.player_id}`;
  const [syllabus, setSyllabus] = useState<SyllabusData | null>(null);
  const [statuses, setStatuses] = useState<Record<string, Status>>(() => {
    try {
      return JSON.parse(localStorage.getItem(storageKey) || '{}');
    } catch {
      return {};
    }
  });
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<'all' | Status>('all');
  const [syncState, setSyncState] = useState<'idle' | 'saving' | 'saved'>('idle');

  useEffect(() => {
    loadDataJson<SyllabusData>('b1_syllabus.json').then(setSyllabus).catch(() => {});
    api
      .getChecklist()
      .then((res) => {
        const merged = res.items as Record<string, Status>;
        setStatuses(merged);
        try {
          localStorage.setItem(storageKey, JSON.stringify(merged));
        } catch {}
      })
      .catch(() => {});
  }, [storageKey]);

  const counts = useMemo(() => {
    let total = 0;
    let done = 0;
    let preparing = 0;
    for (const part of syllabus?.parts || []) {
      for (const cat of part.categories) {
        for (const t of cat.topics) {
          total++;
          const s = statuses[t.id] || 'todo';
          if (s === 'done') done++;
          else if (s === 'preparing') preparing++;
        }
      }
    }
    return { total, done, preparing, pct: total ? Math.round((done / total) * 100) : 0 };
  }, [syllabus, statuses]);

  function toggle(topicId: string) {
    const next = NEXT_STATUS[statuses[topicId] || 'todo'];
    const updated = { ...statuses };
    if (next === 'todo') delete updated[topicId];
    else updated[topicId] = next;
    setStatuses(updated);
    try {
      localStorage.setItem(storageKey, JSON.stringify(updated));
    } catch {}
    setSyncState('saving');
    api
      .saveChecklist(topicId, next)
      .then(() => setSyncState('saved'))
      .catch(() => setSyncState('idle'));
  }

  if (!syllabus) return <p className="text-sm text-slate-500">Loading syllabus...</p>;
  const q = search.trim().toLowerCase();

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-xl font-extrabold text-slate-900">📋 B1 Topics Checklist</h2>
            <p className="text-xs text-slate-500">
              Tap any topic to cycle: To Do → Preparing → Done
            </p>
          </div>
          <span className="text-xs font-semibold text-slate-600">
            {counts.done}/{counts.total} done ({counts.pct}%) · {counts.preparing} preparing
            {syncState === 'saving' ? ' · saving…' : syncState === 'saved' ? ' · synced' : ''}
          </span>
        </div>

        <div className="h-2.5 w-full rounded-full bg-slate-100 overflow-hidden">
          <div
            className="h-full bg-emerald-500 transition-all duration-200"
            style={{ width: `${counts.pct}%` }}
          />
        </div>

        <div className="flex flex-wrap gap-2">
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search topics..."
            className="flex-1 min-w-[180px] rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          />
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value as 'all' | Status)}
            aria-label="Filter status"
            className="rounded-lg px-3 py-1.5 text-xs font-semibold"
          >
            <option value="all">All Statuses</option>
            <option value="todo">To Do</option>
            <option value="preparing">Preparing</option>
            <option value="done">Done</option>
          </select>
        </div>
      </div>

      {syllabus.parts.map((part) => (
        <section key={part.id} className="space-y-3">
          <h3 className="text-sm font-extrabold text-slate-700 uppercase tracking-wide">
            {part.title}
          </h3>
          {part.categories.map((cat) => {
            const visible = cat.topics.filter((t) => {
              const s = statuses[t.id] || 'todo';
              if (filter !== 'all' && s !== filter) return false;
              if (q && !t.label.toLowerCase().includes(q)) return false;
              return true;
            });
            if (visible.length === 0) return null;
            return (
              <div key={cat.id} className="rounded-xl border border-slate-200 bg-white overflow-hidden">
                <div className="border-b border-slate-100 bg-slate-50 px-4 py-2 text-xs font-bold text-slate-700">
                  {cat.title}
                </div>
                <ul className="divide-y divide-slate-100">
                  {visible.map((t) => {
                    const s = statuses[t.id] || 'todo';
                    return (
                      <li key={t.id}>
                        <button
                          type="button"
                          onClick={() => toggle(t.id)}
                          className="flex w-full items-center justify-between gap-3 px-4 py-2.5 text-left text-sm hover:bg-slate-50 cursor-pointer"
                        >
                          <span
                            className={s === 'done' ? 'line-through text-slate-400' : 'text-slate-800'}
                          >
                            {t.label}
                          </span>
                          <span
                            className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${BADGE_STYLE[s]}`}
                          >
                            {BADGE_LABEL[s]}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </div>
            );
          })}
        </section>
      ))}
    </div>
  );
}
