import { useEffect, useState } from 'react';
import { api } from '../api';
import type { LiveFriendPersona, PublicUser, QuotaStatus } from '../types';

export function LiveFriendView({
  user,
  quota,
  onQuotaUpdate,
}: {
  user: PublicUser;
  quota: QuotaStatus | null;
  onQuotaUpdate: (q: QuotaStatus) => void;
}) {
  const [personas, setPersonas] = useState<LiveFriendPersona[]>([]);
  const [levels, setLevels] = useState<Record<string, { label: string }>>({});
  const [scenarios, setScenarios] = useState<{ id: string; label: string }[]>([]);
  const [personaId, setPersonaId] = useState('lukas');
  const [level, setLevel] = useState('B1');
  const [scenarioId, setScenarioId] = useState('free_talk');
  const [customTopic, setCustomTopic] = useState('');
  const [gentle, setGentle] = useState(true);
  const [ownApiKey, setOwnApiKey] = useState('');
  const [templateHtml, setTemplateHtml] = useState('');
  const [srcDoc, setSrcDoc] = useState('');
  const [activePersona, setActivePersona] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api.liveFriendMeta().then((m) => {
      setPersonas(m.personas);
      setLevels(m.levels);
      setScenarios(m.scenarios);
    }).catch(() => {});
    fetch('/live-friend-template')
      .then((r) => r.text())
      .then(setTemplateHtml)
      .catch(() => {});
  }, []);

  // Tick shared demo quota every 30s while a live call is open
  useEffect(() => {
    if (!srcDoc || user.is_master || ownApiKey.trim()) return;
    const id = window.setInterval(() => {
      api.quotaTick(30).then(onQuotaUpdate).catch(() => {});
    }, 30_000);
    return () => window.clearInterval(id);
  }, [srcDoc, user.is_master, ownApiKey, onQuotaUpdate]);

  async function startCall() {
    setError('');
    setBusy(true);
    try {
      let html = templateHtml;
      if (!html) {
        const res = await fetch('/live-friend-template');
        html = await res.text();
        setTemplateHtml(html);
      }
      const session = await api.liveFriendToken({
        personaId,
        level,
        scenarioId,
        gentleCorrections: gentle,
        customTopic,
        apiKey: ownApiKey.trim() || undefined,
      });
      const safeJson = JSON.stringify(session).replace(/<\//g, '<\\/');
      setSrcDoc(html.replace('{{SESSION_CONFIG_JSON}}', safeJson));
      const p = personas.find((x) => x.id === personaId);
      setActivePersona(p ? `${p.avatar} ${p.name} (${p.city})` : 'German Friend');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start voice call.');
    } finally {
      setBusy(false);
    }
  }

  if (srcDoc) {
    return (
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-sm font-bold text-slate-900">
            Talking with {activePersona} · <span className="text-indigo-700">{level}</span>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={startCall}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 cursor-pointer"
            >
              {busy ? 'Reconnecting...' : '🔄 New Call'}
            </button>
            <button
              type="button"
              onClick={() => setSrcDoc('')}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 cursor-pointer"
            >
              ⚙️ Change Friend
            </button>
          </div>
        </div>
        <iframe
          title="Live German Friend"
          srcDoc={srcDoc}
          allow="microphone; autoplay"
          className="w-full h-[640px] rounded-2xl border-0 bg-transparent"
        />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-extrabold text-slate-900">🎙️ Live German Friend</h2>
        <p className="text-xs text-slate-500">
          Headphones recommended. Real-time voice call with live transcripts & Pocket Mode.
        </p>
      </div>

      {quota && !quota.unlimited && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
          Shared demo remaining today:{' '}
          <strong>
            {Math.floor(quota.seconds_remaining / 60)}:
            {String(quota.seconds_remaining % 60).padStart(2, '0')}
          </strong>
          . Optionally paste your own Gemini API key below for unlimited private calls.
        </div>
      )}

      <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
        {personas.map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => setPersonaId(p.id)}
            className={`text-left rounded-xl border-2 p-3.5 transition cursor-pointer ${
              personaId === p.id
                ? 'border-indigo-600 bg-indigo-50'
                : 'border-slate-200 bg-white hover:border-slate-300'
            }`}
          >
            <div className="text-2xl">{p.avatar}</div>
            <div className="font-bold text-sm text-slate-900 mt-1">
              {p.name} <span className="text-xs font-normal text-slate-500">({p.city})</span>
            </div>
            <p className="text-xs text-slate-600 mt-0.5">{p.tagline}</p>
          </button>
        ))}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-4 grid gap-3 sm:grid-cols-2">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Level</label>
          <select
            value={level}
            onChange={(e) => setLevel(e.target.value)}
            className="w-full rounded-lg px-3 py-2 text-sm"
          >
            {Object.entries(levels).map(([id, l]) => (
              <option key={id} value={id}>
                {l.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Scenario</label>
          <select
            value={scenarioId}
            onChange={(e) => setScenarioId(e.target.value)}
            className="w-full rounded-lg px-3 py-2 text-sm"
          >
            {scenarios.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
        </div>

        {scenarioId === 'custom' && (
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Custom Topic</label>
            <input
              type="text"
              value={customTopic}
              onChange={(e) => setCustomTopic(e.target.value)}
              placeholder="e.g. Job interview in Berlin"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            />
          </div>
        )}

        <div className="sm:col-span-2">
          <label className="block text-xs font-semibold text-slate-700 mb-1">
            Your Own Gemini API Key (optional — stays in browser memory only)
          </label>
          <input
            type="password"
            value={ownApiKey}
            onChange={(e) => setOwnApiKey(e.target.value)}
            placeholder="Leave empty to use shared demo key"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          />
        </div>

        <label className="sm:col-span-2 flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer">
          <input
            type="checkbox"
            checked={gentle}
            onChange={(e) => setGentle(e.target.checked)}
            className="h-4 w-4 accent-indigo-600"
          />
          Gentle grammar corrections at the end of a reply
        </label>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      <button
        type="button"
        disabled={busy}
        onClick={startCall}
        className="w-full sm:w-auto rounded-xl bg-indigo-600 px-7 py-3 text-sm font-bold text-white hover:bg-indigo-700 cursor-pointer disabled:opacity-60"
      >
        {busy ? 'Connecting...' : '📞 Start Voice Call'}
      </button>
    </div>
  );
}
