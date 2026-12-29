import { useEffect, useState } from 'react';
import { api } from './api';
import type { PublicUser, QuotaStatus, ViewId } from './types';
import { LoginView } from './views/LoginView';
import { HomeView } from './views/HomeView';
import { PronounQuizView } from './views/PronounQuizView';
import { GenderQuizView } from './views/GenderQuizView';
import { QuizzesView } from './views/QuizzesView';
import { ChecklistView } from './views/ChecklistView';
import { GrammarChartView } from './views/GrammarChartView';
import { LiveFriendView } from './views/LiveFriendView';
import { LsrwView } from './views/LsrwView';
import { ProgressView } from './views/ProgressView';
import { TutorView } from './views/TutorView';
import { MasterView } from './views/MasterView';

const NAV_ITEMS: { id: ViewId; label: string; icon: string; tutorOnly?: boolean; masterOnly?: boolean }[] = [
  { id: 'live_friend', label: 'Live German Friend', icon: '🎙️' },
  { id: 'lsrw', label: 'Practice for Exam (LSRW)', icon: '🎯' },
  { id: 'quizzes', label: 'Quizzes', icon: '🧠' },
  { id: 'checklist', label: 'B1 Syllabus Tracker', icon: '📋' },
  { id: 'progress', label: 'Progress', icon: '📊' },
  { id: 'chart', label: 'Grammar Chart', icon: '📚' },
  { id: 'tutor', label: 'Tutor Dashboard', icon: '🏫', tutorOnly: true },
  { id: 'master', label: 'Master Panel', icon: '👑', masterOnly: true },
];

const VIEW_THEME: Partial<Record<ViewId, string>> = {
  live_friend: 'mod-live',
  lsrw: 'mod-lsrw',
  quizzes: 'mod-quizzes',
  pronoun_quiz: 'mod-pronoun',
  gender_quiz: 'mod-gender',
  checklist: 'mod-checklist',
  chart: 'mod-chart',
  progress: 'mod-progress',
  tutor: 'mod-tutor',
  master: 'mod-master',
};

export default function App() {
  const [user, setUser] = useState<PublicUser | null>(null);
  const [quota, setQuota] = useState<QuotaStatus | null>(null);
  const [checking, setChecking] = useState(true);
  const [view, setView] = useState<ViewId>('home');
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    api
      .me()
      .then((res) => {
        setUser(res.user);
        if (res.quota) setQuota(res.quota);
      })
      .catch(() => setUser(null))
      .finally(() => setChecking(false));
  }, []);

  function navigate(next: ViewId) {
    setView(next);
    setDrawerOpen(false);
    window.scrollTo({ top: 0 });
  }

  async function handleLogout() {
    await api.logout().catch(() => {});
    setUser(null);
    setQuota(null);
    setView('home');
    setDrawerOpen(false);
  }

  if (checking) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
        Loading Deutsch Buddy...
      </div>
    );
  }

  if (!user) {
    return (
      <LoginView
        onAuth={(u, q) => {
          setUser(u);
          setQuota(q);
          setView('home');
        }}
      />
    );
  }

  // Dynamic menu: never show the current view, respect roles, and on Home hide Live Friend + LSRW (already on Home)
  const visibleMenu = NAV_ITEMS.filter((item) => {
    if (item.masterOnly && !user.is_master) return false;
    if (item.tutorOnly && !user.is_tutor) return false;
    if (item.id === view) return false;
    if (view === 'home' && (item.id === 'live_friend' || item.id === 'lsrw')) return false;
    return true;
  });

  return (
    <div className="min-h-screen" style={{ backgroundColor: 'var(--c-surface-bg)', color: 'var(--c-text-primary)' }}>
      {/* Single-line header with true geometric centering across all screen sizes */}
      <header className="sticky top-0 z-30 app-header">
        <div className="de-stripe" aria-hidden="true" />
        <div className="mx-auto grid h-14 max-w-6xl grid-cols-[1fr_auto_1fr] items-center gap-2 px-3 sm:px-5">
          <div className="flex items-center justify-self-start min-w-0">
            <button
              type="button"
              data-open={drawerOpen}
              onClick={() => setDrawerOpen((o) => !o)}
              aria-label="Toggle menu"
              aria-expanded={drawerOpen}
              className="menu-btn shrink-0 inline-flex items-center gap-1.5 rounded-lg border px-2 sm:px-2.5 py-1.5 text-xs font-semibold cursor-pointer"
              style={{
                backgroundColor: 'var(--c-brand-primarySoft)',
                borderColor: 'var(--c-brand-primaryBorder)',
                color: 'var(--c-brand-primary)',
              }}
            >
              <span className="menu-icon" aria-hidden="true">
                {drawerOpen ? '✕' : '☰'}
              </span>
              <span>Menu</span>
            </button>
          </div>

          <button
            type="button"
            onClick={() => navigate('home')}
            className="truncate text-center text-xs sm:text-base font-extrabold cursor-pointer transition hover:opacity-80 px-1"
            style={{ color: 'var(--c-text-primary)' }}
          >
            German B1 Master Hub
          </button>

          <div className="flex items-center gap-1.5 sm:gap-2 justify-self-end shrink-0">
            <div
              title={`${user.name} (${user.role})`}
              className="flex h-8 w-8 items-center justify-center rounded-full border text-sm"
              style={{
                backgroundColor: 'var(--c-modules-checklistSoft)',
                borderColor: 'var(--c-surface-border)',
              }}
            >
              {user.avatar}
            </div>
            <button
              type="button"
              onClick={handleLogout}
              title="Sign out"
              aria-label="Sign out"
              className="flex h-8 w-8 items-center justify-center rounded-full border bg-white text-sm text-slate-700 hover:bg-rose-50 hover:text-rose-600 hover:border-rose-300 cursor-pointer transition"
              style={{ borderColor: 'var(--c-surface-border)' }}
            >
              ⎋
            </button>
          </div>
        </div>
      </header>

      {/* Smooth animated left-side slide-out drawer */}
      <div
        className="drawer-root fixed inset-0 z-40 flex"
        data-open={drawerOpen}
        aria-hidden={!drawerOpen}
      >
        <nav
          aria-label="Modules"
          className="drawer-panel w-68 max-w-[82vw] h-full bg-white border-r p-4 flex flex-col gap-1.5"
          style={{ borderColor: 'var(--c-surface-border)' }}
        >
          <div className="de-stripe -mx-4 -mt-4 mb-3" aria-hidden="true" />
          <div className="flex items-center justify-between pb-3 mb-2 border-b border-slate-100">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Modules
            </span>
            <button
              type="button"
              onClick={() => setDrawerOpen(false)}
              aria-label="Close menu"
              className="h-7 w-7 rounded-md text-slate-500 hover:bg-slate-100 cursor-pointer"
            >
              ✕
            </button>
          </div>
          {visibleMenu.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => navigate(item.id)}
              className="drawer-item flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-sm font-semibold text-slate-800 cursor-pointer"
            >
              <span className="text-base">{item.icon}</span>
              <span>{item.label}</span>
            </button>
          ))}
          {quota && !quota.unlimited && (
            <div className="mt-auto pt-3 border-t border-slate-100 text-[11px] text-slate-500">
              Daily demo time left:{' '}
              <strong className="text-slate-700">
                {Math.floor(quota.seconds_remaining / 60)}:
                {String(quota.seconds_remaining % 60).padStart(2, '0')}
              </strong>
            </div>
          )}
        </nav>
        <button
          type="button"
          aria-label="Close menu backdrop"
          onClick={() => setDrawerOpen(false)}
          className="drawer-backdrop flex-1 cursor-default"
        />
      </div>

      <main className="mx-auto max-w-6xl px-3 sm:px-5 py-5">
        <div key={view} className="view-enter">
          {view === 'home' ? (
            <HomeView user={user} onNavigate={navigate} />
          ) : (
            <div className={`mod-shell ${VIEW_THEME[view] || ''}`}>
              {view === 'lsrw' && <LsrwView />}
              {view === 'quizzes' && <QuizzesView user={user} />}
              {view === 'pronoun_quiz' && <PronounQuizView user={user} />}
              {view === 'gender_quiz' && <GenderQuizView user={user} />}
              {view === 'checklist' && <ChecklistView user={user} />}
              {view === 'progress' && <ProgressView />}
              {view === 'chart' && <GrammarChartView />}
              {view === 'tutor' && user.is_tutor && <TutorView />}
              {view === 'master' && user.is_master && <MasterView />}
              {view === 'live_friend' && (
                <LiveFriendView user={user} quota={quota} onQuotaUpdate={setQuota} />
              )}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
