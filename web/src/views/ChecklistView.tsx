import { useEffect, useMemo, useState } from 'react';
import { api, loadDataJson } from '../api';
import type { PublicUser, SyllabusData } from '../types';

type Status = 'todo' | 'preparing' | 'done';

const LEVEL_BADGE: Record<string, string> = {
  part1: 'A2',
  part2: 'B1',
  part3: 'Vocab',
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
  const [levelFilter, setLevelFilter] = useState('all');
  const [doneFilter, setDoneFilter] = useState<'all' | 'remaining' | 'done'>('all');
  const [openParts, setOpenParts] = useState<Record<string, boolean>>({});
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
    for (const part of syllabus?.parts || []) {
      for (const cat of part.categories) {
        for (const t of cat.topics) {
          total++;
          if (statuses[t.id] === 'done') done++;
        }
      }
    }
    return { total, done, pct: total ? Math.round((done / total) * 100) : 0 };
  }, [syllabus, statuses]);

  function toggleCheck(topicId: string) {
    const next: Status = statuses[topicId] === 'done' ? 'todo' : 'done';
    const updated = { ...statuses };
    if (next === 'todo') delete updated[topicId];
    else updated[topicId] = 'done';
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

  function togglePart(partId: string) {
    setOpenParts((prev) => ({ ...prev, [partId]: !prev[partId] }));
  }

  if (!syllabus) return <p className="text-sm text-slate-500">Loading syllabus...</p>;
  const q = search.trim().toLowerCase();

  return (
    <div className="space-y-4">
      <div className="ui-card p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-xl font-extrabold">📋 B1 Topics Checklist</h2>
            <p className="text-xs text-slate-500">
              Select a level below and check off each topic as you finish it.
            </p>
          </div>
          <span className="text-xs font-bold text-slate-700">
            {counts.done}/{counts.total} checked ({counts.pct}%)
            {syncState === 'saving' ? ' · saving…' : syncState === 'saved' ? ' · synced' : ''}
          </span>
        </div>

        <div className="h-2.5 w-full rounded-full bg-slate-200 overflow-hidden">
          <div
            className="h-full rounded-full transition-[width] duration-300"
            style={{ width: `${counts.pct}%`, backgroundColor: 'var(--c-status-success)' }}
          />
        </div>

        <div className="grid gap-2 sm:grid-cols-[1fr_auto_auto]">
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search topics..."
            className="rounded-lg px-3 py-2 text-sm ui-input"
          />
          <select
            value={levelFilter}
            onChange={(e) => {
              setLevelFilter(e.target.value);
              if (e.target.value !== 'all') {
                setOpenParts((prev) => ({ ...prev, [e.target.value]: true }));
              }
            }}
            aria-label="Filter by level"
            className="rounded-lg px-3 py-2 text-xs"
          >
            <option value="all">All Levels (A2 / B1)</option>
            {syllabus.parts.map((p) => (
              <option key={p.id} value={p.id}>
                {LEVEL_BADGE[p.id] || p.id} — {p.title.replace(/^Part \d+:\s*/i, '')}
              </option>
            ))}
          </select>
          <select
            value={doneFilter}
            onChange={(e) => setDoneFilter(e.target.value as 'all' | 'remaining' | 'done')}
            aria-label="Filter checked status"
            className="rounded-lg px-3 py-2 text-xs"
          >
            <option value="all">All Topics</option>
            <option value="remaining">Unchecked</option>
            <option value="done">Checked</option>
          </select>
        </div>
      </div>

      <div className="space-y-3">
        {syllabus.parts
          .filter((part) => levelFilter === 'all' || part.id === levelFilter)
          .map((part) => {
            let partTotal = 0;
            let partDone = 0;
            for (const cat of part.categories) {
              for (const t of cat.topics) {
                partTotal++;
                if (statuses[t.id] === 'done') partDone++;
              }
            }
            const partPct = partTotal ? Math.round((partDone / partTotal) * 100) : 0;

            const filteredCats = part.categories
              .map((cat) => ({
                ...cat,
                topics: cat.topics.filter((t) => {
                  const checked = statuses[t.id] === 'done';
                  if (doneFilter === 'done' && !checked) return false;
                  if (doneFilter === 'remaining' && checked) return false;
                  if (q && !t.label.toLowerCase().includes(q)) return false;
                  return true;
                }),
              }))
              .filter((c) => c.topics.length > 0);

            if ((q || doneFilter !== 'all') && filteredCats.length === 0) return null;

            const isOpen = Boolean(openParts[part.id] || q || levelFilter === part.id);
            const badge = LEVEL_BADGE[part.id] || 'B1';

            return (
              <section key={part.id} className="ui-card overflow-hidden">
                <button
                  type="button"
                  onClick={() => togglePart(part.id)}
                  aria-expanded={isOpen}
                  className="flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left cursor-pointer hover:bg-slate-50"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span
                      className="shrink-0 rounded-md px-2 py-0.5 text-[11px] font-extrabold text-white"
                      style={{ backgroundColor: 'var(--mod-accent, var(--c-brand-primary))' }}
                    >
                      {badge}
                    </span>
                    <span className="truncate text-sm font-extrabold text-slate-900">
                      {part.title.replace(/^Part \d+:\s*/i, '')}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <span className="hidden sm:inline text-xs font-semibold text-slate-500">
                      {partDone}/{partTotal} ({partPct}%)
                    </span>
                    <span
                      className="inline-block text-xs font-bold text-slate-500 transition-transform duration-200"
                      style={{ transform: isOpen ? 'rotate(90deg)' : 'rotate(0deg)' }}
                      aria-hidden="true"
                    >
                      ▸
                    </span>
                  </div>
                </button>

                {isOpen && (
                  <div className="dropdown-panel border-t border-slate-100 px-3 sm:px-4 pb-4 pt-3 space-y-3 bg-white">
                    {filteredCats.map((cat) => (
                      <div key={cat.id} className="rounded-xl border border-slate-200 overflow-hidden">
                        <div className="border-b border-slate-100 bg-slate-50 px-3.5 py-2 text-xs font-bold text-slate-700">
                          {cat.title}
                        </div>
                        <ul className="divide-y divide-slate-100">
                          {cat.topics.map((t) => {
                            const checked = statuses[t.id] === 'done';
                            return (
                              <li key={t.id}>
                                <label
                                  className="flex w-full items-center gap-3 px-3.5 py-2.5 text-sm cursor-pointer transition hover:bg-slate-50"
                                  style={
                                    checked
                                      ? { backgroundColor: 'var(--c-status-successSoft)' }
                                      : undefined
                                  }
                                >
                                  <input
                                    type="checkbox"
                                    checked={checked}
                                    onChange={() => toggleCheck(t.id)}
                                    className="h-4.5 w-4.5 shrink-0 rounded accent-emerald-700 cursor-pointer"
                                  />
                                  <span
                                    className={
                                      checked
                                        ? 'line-through text-slate-500'
                                        : 'text-slate-900 font-medium'
                                    }
                                  >
                                    {t.label}
                                  </span>
                                </label>
                              </li>
                            );
                          })}
                        </ul>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            );
          })}
      </div>
    </div>
  );
}
