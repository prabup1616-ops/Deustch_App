import { useEffect, useState } from 'react';
import { api } from '../api';

export function MasterView() {
  const [tab, setTab] = useState<'users' | 'ips' | 'data'>('users');
  const [accounts, setAccounts] = useState<Awaited<ReturnType<typeof api.masterAccounts>>['accounts']>([]);
  const [ips, setIps] = useState<Awaited<ReturnType<typeof api.masterIps>>['rows']>([]);
  const [limitSec, setLimitSec] = useState(1800);
  const [targetId, setTargetId] = useState('');
  const [newRole, setNewRole] = useState('user');
  const [newPw, setNewPw] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  async function loadUsers() {
    const r = await api.masterAccounts();
    setAccounts(r.accounts);
    if (!targetId && r.accounts[0]) {
      setTargetId(r.accounts[0].player_id);
      setNewRole(r.accounts[0].role);
    }
  }

  async function loadIps() {
    const r = await api.masterIps();
    setIps(r.rows);
    setLimitSec(r.limit_seconds);
  }

  useEffect(() => {
    if (tab === 'users' || tab === 'data') loadUsers().catch((e) => setErr(e.message));
    if (tab === 'ips') loadIps().catch((e) => setErr(e.message));
  }, [tab]);

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-extrabold">👑 Master Control Panel</h2>
        <p className="text-xs text-slate-500">
          Manage user roles, passwords, daily IP demo caps, scores, and cached exercises.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {(
          [
            ['users', '👥 User Accounts'],
            ['ips', '⏱️ Daily IP Limits'],
            ['data', '🧹 Scores & Cache'],
          ] as const
        ).map(([k, label]) => (
          <button
            key={k}
            type="button"
            onClick={() => {
              setTab(k);
              setMsg('');
              setErr('');
            }}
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

      {tab === 'users' && (
        <div className="space-y-4">
          <div className="ui-card p-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3">User</th>
                  <th className="py-2 pr-3">Role</th>
                  <th className="py-2 pr-3">Email</th>
                  <th className="py-2">Created</th>
                </tr>
              </thead>
              <tbody>
                {accounts.map((a) => (
                  <tr key={a.player_id} className="border-b border-slate-100 last:border-0">
                    <td className="py-2 pr-3 font-semibold">
                      {a.avatar} {a.display_name} ({a.player_id})
                    </td>
                    <td className="py-2 pr-3 font-bold uppercase text-blue-700">{a.role}</td>
                    <td className="py-2 pr-3">{a.email || '—'}</td>
                    <td className="py-2 text-slate-500">{String(a.created_at || '').slice(0, 10)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="ui-card p-4 grid gap-3 sm:grid-cols-2">
            <select
              value={targetId}
              onChange={(e) => {
                setTargetId(e.target.value);
                const found = accounts.find((x) => x.player_id === e.target.value);
                if (found) setNewRole(found.role);
              }}
              className="sm:col-span-2 rounded-lg px-3 py-2 text-sm"
            >
              {accounts.map((a) => (
                <option key={a.player_id} value={a.player_id}>
                  {a.display_name} ({a.player_id}) — {a.role}
                </option>
              ))}
            </select>

            <div className="flex gap-2">
              <select
                value={newRole}
                onChange={(e) => setNewRole(e.target.value)}
                className="flex-1 rounded-lg px-3 py-2 text-sm"
              >
                <option value="user">user</option>
                <option value="tutor">tutor</option>
                <option value="master">master</option>
              </select>
              <button
                type="button"
                onClick={async () => {
                  try {
                    await api.masterSetRole(targetId, newRole);
                    setMsg(`Updated ${targetId} role to ${newRole}.`);
                    loadUsers();
                  } catch (e) {
                    setErr(e instanceof Error ? e.message : 'Failed.');
                  }
                }}
                className="btn-primary px-4 py-2 text-xs cursor-pointer"
              >
                Save Role
              </button>
            </div>

            <div className="flex gap-2">
              <input
                type="password"
                value={newPw}
                onChange={(e) => setNewPw(e.target.value)}
                placeholder="New password (6+ chars)"
                className="flex-1 rounded-lg px-3 py-2 text-sm ui-input"
              />
              <button
                type="button"
                onClick={async () => {
                  try {
                    await api.masterResetPassword(targetId, newPw);
                    setMsg(`Reset password for ${targetId}.`);
                    setNewPw('');
                  } catch (e) {
                    setErr(e instanceof Error ? e.message : 'Failed.');
                  }
                }}
                className="btn-primary px-4 py-2 text-xs cursor-pointer"
              >
                Reset PW
              </button>
            </div>

            <button
              type="button"
              onClick={async () => {
                try {
                  await api.masterDeleteAccount(targetId);
                  setMsg(`Deleted ${targetId} (master accounts are protected).`);
                  loadUsers();
                } catch (e) {
                  setErr(e instanceof Error ? e.message : 'Failed.');
                }
              }}
              className="sm:col-span-2 rounded-lg border border-rose-300 bg-rose-50 py-2 text-xs font-bold text-rose-700 cursor-pointer"
            >
              Delete Selected Non-Master Account
            </button>
          </div>
        </div>
      )}

      {tab === 'ips' && (
        <div className="ui-card p-4 space-y-3">
          {ips.length === 0 ? (
            <p className="text-xs text-slate-500">No IP usage recorded today.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-xs">
              {ips.map((r) => (
                <li key={r.ip_address} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <span>
                    <strong>{r.ip_address}</strong> — {Math.round(r.seconds_used / 60)}m /{' '}
                    {Math.round(limitSec / 60)}m used
                  </span>
                  <button
                    type="button"
                    onClick={async () => {
                      await api.masterResetIp(r.ip_address);
                      setMsg(`Reset ${r.ip_address}.`);
                      loadIps();
                    }}
                    className="rounded-lg border border-slate-300 px-3 py-1 font-semibold cursor-pointer"
                  >
                    Reset
                  </button>
                </li>
              ))}
            </ul>
          )}
          <button
            type="button"
            onClick={async () => {
              await api.masterResetIp();
              setMsg('Reset all IP limits for today.');
              loadIps();
            }}
            className="btn-primary px-4 py-2 text-xs cursor-pointer"
          >
            Reset ALL IP Limits
          </button>
        </div>
      )}

      {tab === 'data' && (
        <div className="ui-card p-4 space-y-3">
          <select
            value={targetId}
            onChange={(e) => setTargetId(e.target.value)}
            className="w-full rounded-lg px-3 py-2 text-sm"
          >
            {accounts.map((a) => (
              <option key={a.player_id} value={a.player_id}>
                {a.display_name} ({a.player_id})
              </option>
            ))}
          </select>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={async () => {
                await api.masterClearScores(targetId);
                setMsg(`Cleared quiz scores for ${targetId}.`);
              }}
              className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 text-xs font-bold text-amber-800 cursor-pointer"
            >
              Clear Quiz Scores
            </button>
            <button
              type="button"
              onClick={async () => {
                await api.masterClearLsrw(targetId);
                setMsg(`Cleared LSRW history for ${targetId}.`);
              }}
              className="rounded-lg border border-rose-300 bg-rose-50 px-4 py-2 text-xs font-bold text-rose-700 cursor-pointer"
            >
              Clear LSRW History
            </button>
            <button
              type="button"
              onClick={async () => {
                await api.masterClearCache();
                setMsg('Cleared cached LSRW exercise bank.');
              }}
              className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-bold cursor-pointer"
            >
              Clear Exercise Bank Cache
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
