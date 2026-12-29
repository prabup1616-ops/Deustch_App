import { useState } from 'react';
import { api } from '../api';
import type { PublicUser, QuotaStatus } from '../types';

export function LoginView({
  onAuth,
}: {
  onAuth: (user: PublicUser, quota: QuotaStatus) => void;
}) {
  const [mode, setMode] = useState<'login' | 'signup'>('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [email, setEmail] = useState('');
  const [batchCode, setBatchCode] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      if (mode === 'login') {
        const res = await api.login(username, password);
        onAuth(res.user, res.quota);
      } else {
        const res = await api.register({
          username,
          password,
          confirmPassword,
          email,
          batchCode,
        });
        onAuth(res.user, res.quota);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="min-h-screen flex items-center justify-center px-4 py-8"
      style={{
        background:
          'radial-gradient(circle at top, var(--c-brand-primarySoft) 0%, var(--c-surface-bg) 55%)',
      }}
    >
      <div className="w-full max-w-md ui-card overflow-hidden">
        <div className="de-stripe" aria-hidden="true" />
        <div className="p-6">
          <div className="text-center mb-5">
            <div
              className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-2xl text-2xl"
              style={{ backgroundColor: 'var(--c-brand-primarySoft)' }}
            >
              🇩🇪
            </div>
            <h1 className="text-xl font-extrabold" style={{ color: 'var(--c-text-primary)' }}>
              Deutsch Buddy
            </h1>
            <p className="text-sm mt-1" style={{ color: 'var(--c-text-secondary)' }}>
              German B1 Prep & Live Voice Practice
            </p>
          </div>

          <div
            className="grid grid-cols-2 gap-1.5 rounded-xl p-1 mb-5"
            style={{ backgroundColor: 'var(--c-surface-bg)' }}
          >
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setError('');
              }}
              className="rounded-lg py-2 text-sm font-semibold transition cursor-pointer"
              style={
                mode === 'login'
                  ? {
                      backgroundColor: 'var(--c-surface-card)',
                      color: 'var(--c-brand-primary)',
                      boxShadow: '0 1px 2px rgba(15, 23, 42, 0.08)',
                    }
                  : { color: 'var(--c-text-secondary)' }
              }
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('signup');
                setError('');
              }}
              className="rounded-lg py-2 text-sm font-semibold transition cursor-pointer"
              style={
                mode === 'signup'
                  ? {
                      backgroundColor: 'var(--c-surface-card)',
                      color: 'var(--c-brand-primary)',
                      boxShadow: '0 1px 2px rgba(15, 23, 42, 0.08)',
                    }
                  : { color: 'var(--c-text-secondary)' }
              }
            >
              Create Account
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-3.5">
            <div>
              <label
                className="block text-xs font-semibold mb-1"
                style={{ color: 'var(--c-text-primary)' }}
              >
                {mode === 'login' ? 'Username or Email' : 'Username'}
              </label>
              <input
                type="text"
                required
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder={mode === 'login' ? 'e.g. prabu' : 'Choose a username'}
                className="w-full rounded-xl px-3.5 py-2.5 text-sm ui-input"
              />
            </div>

            {mode === 'signup' && (
              <>
                <div>
                  <label
                    className="block text-xs font-semibold mb-1"
                    style={{ color: 'var(--c-text-primary)' }}
                  >
                    Email (optional)
                  </label>
                  <input
                    type="email"
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full rounded-xl px-3.5 py-2.5 text-sm ui-input"
                  />
                </div>
                <div>
                  <label
                    className="block text-xs font-semibold mb-1"
                    style={{ color: 'var(--c-text-primary)' }}
                  >
                    Class / Batch Code (optional)
                  </label>
                  <input
                    type="text"
                    value={batchCode}
                    onChange={(e) => setBatchCode(e.target.value)}
                    placeholder="From your tutor, if you have one"
                    className="w-full rounded-xl px-3.5 py-2.5 text-sm ui-input"
                  />
                </div>
              </>
            )}

            <div>
              <label
                className="block text-xs font-semibold mb-1"
                style={{ color: 'var(--c-text-primary)' }}
              >
                Password
              </label>
              <input
                type="password"
                required
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 6 characters"
                className="w-full rounded-xl px-3.5 py-2.5 text-sm ui-input"
              />
            </div>

            {mode === 'signup' && (
              <div>
                <label
                  className="block text-xs font-semibold mb-1"
                  style={{ color: 'var(--c-text-primary)' }}
                >
                  Confirm Password
                </label>
                <input
                  type="password"
                  required
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Repeat password"
                  className="w-full rounded-xl px-3.5 py-2.5 text-sm ui-input"
                />
              </div>
            )}

            {error && (
              <div
                className="rounded-lg border px-3 py-2 text-xs font-medium"
                style={{
                  backgroundColor: 'var(--c-status-dangerSoft)',
                  borderColor: 'var(--c-status-danger)',
                  color: 'var(--c-status-danger)',
                }}
              >
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={busy}
              className="w-full py-2.5 text-sm btn-primary cursor-pointer disabled:opacity-60"
            >
              {busy
                ? 'Please wait...'
                : mode === 'login'
                  ? 'Sign In'
                  : 'Create Account'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
