import { useEffect, useState } from 'react';
import { api, loadDataJson } from '../api';
import type { SyllabusData } from '../types';

export function TutorView() {
  const [tab, setTab] = useState<'batches' | 'progress' | 'flags'>('batches');
  const [batches, setBatches] = useState<Awaited<ReturnType<typeof api.tutorBatches>>['batches']>([]);
  const [syllabusOpts, setSyllabusOpts] = useState<string[]>([]);
  const [batchName, setBatchName] = useState('');
  const [batchCode, setBatchCode] = useState('');
  const [selCode, setSelCode] = useState('');
  const [assignTopic, setAssignTopic] = useState('');
  const [assignCustom, setAssignCustom] = useState('');
  const [assignNote, setAssignNote] = useState('');
  const [progressRows, setProgressRows] = useState<Awaited<ReturnType<typeof api.tutorProgress>>['rows']>([]);
  const [flags, setFlags] = useState<Awaited<ReturnType<typeof api.tutorFlags>>['flags']>([]);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  async function refreshBatches() {
    const res = await api.tutorBatches();
    setBatches(res.batches);
    if (!selCode && res.batches[0]) setSelCode(res.batches[0].batch_code);
  }

  useEffect(() => {
    refreshBatches().catch((e) => setErr(e.message));
    loadDataJson<SyllabusData>('b1_syllabus.json')
      .then((syl) => {
        const seen = new Set<string>();
        const list: string[] = [];
        for (const p of syl.parts)
          for (const c of p.categories)
            for (const t of c.topics) {
              const v = t.lsrw_topic || t.label;
              if (v && !seen.has(v)) {
                seen.add(v);
                list.push(v);
              }
            }
        setSyllabusOpts(list);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (tab === 'progress' && selCode) {
      api
        .tutorProgress(selCode)
        .then((r) => setProgressRows(r.rows))
        .catch(() => {});
    } else if (tab === 'flags') {
      api
        .tutorFlags()
        .then((r) => setFlags(r.flags))
        .catch(() => {});
    }
  }, [tab, selCode]);

  async function createBatch(e: React.FormEvent) {
    e.preventDefault();
    setErr('');
    setMsg('');
    try {
      const r = await api.tutorCreateBatch(batchName, batchCode);
      setMsg(`Created batch "${r.batch_name}" — Join Code: ${r.batch_code}`);
      setBatchName('');
      setBatchCode('');
      await refreshBatches();
      setSelCode(r.batch_code);
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : 'Failed to create batch.');
    }
  }

  async function saveAssignment(e: React.FormEvent) {
    e.preventDefault();
    setErr('');
    setMsg('');
    const finalTopic = assignCustom.trim() || assignTopic.trim();
    try {
      await api.tutorAssignTopic(selCode, finalTopic, assignNote.trim());
      setMsg(`Assigned "${finalTopic || '(cleared)'}" to ${selCode}.`);
      await refreshBatches();
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : 'Failed to assign topic.');
    }
  }

  async function handleFlag(id: number, status: 'resolved' | 'dismissed') {
    await api.tutorResolveFlag(id, status).catch(() => {});
    setFlags((prev) => prev.filter((f) => f.id !== id));
  }

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-extrabold">🏫 Tutor Dashboard</h2>
        <p className="text-xs text-slate-500">
          Manage batches, assign topics, track student progress, and review flagged questions.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {(
          [
            ['batches', '📚 Batches & Topic'],
            ['progress', '📊 Student Progress'],
            ['flags', '🚩 Flagged Questions'],
          ] as const
        ).map(([k, label]) => (
          <button
            key={k}
            type="button"
            onClick={() => setTab(k)}
            className="rounded-xl border px-3.5 py-2 text-xs font-bold cursor-pointer"
            style={
              tab === k
                ? { backgroundColor: 'var(--c-brand-primary)', borderColor: 'var(--c-brand-primary)', color: '#fff' }
                : { backgroundColor: '#fff', borderColor: 'var(--c-surface-border)' }
            }
          >
            {label}
          </button>
        ))}
      </div>

      {msg && <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-2 text-xs text-emerald-800">{msg}</div>}
      {err && <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-2 text-xs text-rose-700">{err}</div>}

      {tab === 'batches' && (
        <div className="space-y-4">
          <form onSubmit={createBatch} className="ui-card p-4 space-y-3">
            <h3 className="text-sm font-bold">Create New Batch</h3>
            <div className="grid gap-2 sm:grid-cols-[2fr_1fr_auto]">
              <input
                type="text"
                required
                value={batchName}
                onChange={(e) => setBatchName(e.target.value)}
                placeholder="Batch name (e.g. Morning B1 Group)"
                className="rounded-lg px-3 py-2 text-sm ui-input"
              />
              <input
                type="text"
                value={batchCode}
                onChange={(e) => setBatchCode(e.target.value)}
                placeholder="Join code (optional)"
                className="rounded-lg px-3 py-2 text-sm ui-input"
              />
              <button type="submit" className="btn-primary px-4 py-2 text-xs cursor-pointer">
                + Create
              </button>
            </div>
          </form>

          {batches.length > 0 && (
            <form onSubmit={saveAssignment} className="ui-card p-4 space-y-3">
              <h3 className="text-sm font-bold">Assign Today's Topic</h3>
              <select
                value={selCode}
                onChange={(e) => setSelCode(e.target.value)}
                className="w-full rounded-lg px-3 py-2 text-sm"
              >
                {batches.map((b) => (
                  <option key={b.batch_code} value={b.batch_code}>
                    {b.batch_name} ({b.batch_code})
                  </option>
                ))}
              </select>
              <select
                value={assignTopic}
                onChange={(e) => setAssignTopic(e.target.value)}
                className="w-full rounded-lg px-3 py-2 text-sm"
              >
                <option value="">Pick from B1 syllabus...</option>
                {syllabusOpts.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={assignCustom}
                onChange={(e) => setAssignCustom(e.target.value)}
                placeholder="Or type custom topic..."
                className="w-full rounded-lg px-3 py-2 text-sm ui-input"
              />
              <input
                type="text"
                value={assignNote}
                onChange={(e) => setAssignNote(e.target.value)}
                placeholder="Short note for students (optional)"
                className="w-full rounded-lg px-3 py-2 text-sm ui-input"
              />
              <button type="submit" className="btn-primary px-5 py-2 text-xs cursor-pointer">
                📌 Assign Topic
              </button>
            </form>
          )}

          <div className="ui-card p-4 overflow-x-auto">
            <h3 className="text-sm font-bold mb-2">Your Batches</h3>
            {batches.length === 0 ? (
              <p className="text-xs text-slate-500">No batches created yet.</p>
            ) : (
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3">Batch</th>
                    <th className="py-2 pr-3">Join Code</th>
                    <th className="py-2">Assigned Topic</th>
                  </tr>
                </thead>
                <tbody>
                  {batches.map((b) => (
                    <tr key={b.batch_code} className="border-b border-slate-100 last:border-0">
                      <td className="py-2 pr-3 font-semibold">{b.batch_name}</td>
                      <td className="py-2 pr-3 font-mono font-bold text-blue-700">{b.batch_code}</td>
                      <td className="py-2">{b.assigned_topic || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {tab === 'progress' && (
        <div className="ui-card p-4 space-y-3 overflow-x-auto">
          {batches.length > 0 && (
            <select
              value={selCode}
              onChange={(e) => setSelCode(e.target.value)}
              className="rounded-lg px-3 py-2 text-sm"
            >
              {batches.map((b) => (
                <option key={b.batch_code} value={b.batch_code}>
                  {b.batch_name} ({b.batch_code})
                </option>
              ))}
            </select>
          )}
          {progressRows.length === 0 ? (
            <p className="text-xs text-slate-500">No students have joined this batch yet.</p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3">Student</th>
                  <th className="py-2 pr-3">Done</th>
                  <th className="py-2 pr-3">Studying</th>
                  <th className="py-2 pr-3">LSRW</th>
                  <th className="py-2">Quiz Avg</th>
                </tr>
              </thead>
              <tbody>
                {progressRows.map((r) => (
                  <tr key={r.player_id} className="border-b border-slate-100 last:border-0">
                    <td className="py-2 pr-3 font-semibold">
                      {r.avatar} {r.display_name}
                    </td>
                    <td className="py-2 pr-3">{r.topics_done}/110</td>
                    <td className="py-2 pr-3">{r.topics_preparing}</td>
                    <td className="py-2 pr-3">{r.lsrw_attempts}</td>
                    <td className="py-2">{r.quiz_attempts > 0 ? `${r.quiz_avg} / 5` : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === 'flags' && (
        <div className="space-y-3">
          {flags.length === 0 ? (
            <div className="ui-card p-5 text-sm text-emerald-700">🎉 No open flagged questions!</div>
          ) : (
            flags.map((f) => (
              <div key={f.id} className="ui-card p-4 space-y-2 text-xs">
                <div className="font-bold text-slate-900">
                  🚩 [{f.module.toUpperCase()}] {f.topic || 'General'} — {f.player_id}
                </div>
                {f.question_preview && <p className="text-slate-700">{f.question_preview}</p>}
                {f.note && <p className="italic text-slate-500">Note: {f.note}</p>}
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => handleFlag(f.id, 'resolved')}
                    className="rounded-lg bg-emerald-600 px-3 py-1 font-bold text-white cursor-pointer"
                  >
                    Mark Resolved
                  </button>
                  <button
                    type="button"
                    onClick={() => handleFlag(f.id, 'dismissed')}
                    className="rounded-lg border border-slate-300 px-3 py-1 font-semibold cursor-pointer"
                  >
                    Dismiss
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
