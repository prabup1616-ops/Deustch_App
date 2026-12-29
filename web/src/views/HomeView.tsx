import type { PublicUser, ViewId } from '../types';

const SECONDARY_CARDS: {
  id: ViewId;
  icon: string;
  title: string;
  desc: string;
  accentVar: string;
  softVar: string;
  borderVar: string;
}[] = [
  {
    id: 'quizzes',
    icon: '🧠',
    title: 'Quizzes',
    desc: 'Includes Pronoun Quiz (Possessivartikel) & Gender Quiz (der / die / das) — timed drills with leaderboards.',
    accentVar: 'var(--c-modules-quizzes)',
    softVar: 'var(--c-modules-quizzesSoft)',
    borderVar: 'var(--c-modules-quizzesBorder)',
  },
  {
    id: 'checklist',
    icon: '📋',
    title: 'B1 Syllabus Tracker',
    desc: 'Check off all 110 A2 & B1 exam topics by level and track what is left.',
    accentVar: 'var(--c-modules-checklist)',
    softVar: 'var(--c-modules-checklistSoft)',
    borderVar: 'var(--c-modules-checklistBorder)',
  },
  {
    id: 'progress',
    icon: '📊',
    title: 'Progress',
    desc: 'Goethe B1 readiness score, 4-module breakdown & weak topics.',
    accentVar: 'var(--c-modules-progress)',
    softVar: 'var(--c-modules-progressSoft)',
    borderVar: 'var(--c-modules-progressBorder)',
  },
];

export function HomeView({
  user,
  onNavigate,
}: {
  user: PublicUser;
  onNavigate: (view: ViewId) => void;
}) {
  return (
    <div className="space-y-6">
      {/* Desktop German flagship hero; hidden on mobile for clean compact start */}
      <div className="hidden md:flex items-center justify-between gap-4 rounded-2xl hero-banner px-7 py-6">
        <div>
          <div className="text-[11px] font-bold uppercase tracking-[0.14em] text-amber-300">
            Deutsch · Goethe-Zertifikat B1
          </div>
          <h2 className="text-2xl font-extrabold mt-1">
            Willkommen, {user.name} {user.avatar}
          </h2>
          <p className="text-sm text-stone-200 mt-1">
            Speak live, practice all 4 exam modules, drill quizzes & track your syllabus in one place.
          </p>
        </div>
        <div className="hidden lg:flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-white/10 text-3xl border border-white/20">
          🇩🇪
        </div>
      </div>

      {/* TIER 1 — Primary practice modules (strongest visual emphasis) */}
      <div className="space-y-2.5">
        <div
          className="hidden md:block text-[11px] font-extrabold uppercase tracking-[0.12em]"
          style={{ color: 'var(--c-text-muted)' }}
        >
          Core Practice
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          <button
            type="button"
            onClick={() => onNavigate('live_friend')}
            className="text-left ui-card ui-card-interactive p-5 sm:p-6 cursor-pointer flex flex-col"
            style={{
              borderTop: '5px solid var(--c-modules-liveFriend)',
              borderColor: 'var(--c-modules-liveFriendBorder)',
            }}
          >
            <div className="flex items-center justify-between gap-2">
              <div
                className="flex h-11 w-11 items-center justify-center rounded-xl text-2xl"
                style={{ backgroundColor: 'var(--c-modules-liveFriendSoft)' }}
              >
                🎙️
              </div>
              <span
                className="rounded-full px-3 py-1 text-[11px] font-extrabold uppercase tracking-wide"
                style={{
                  backgroundColor: 'var(--c-modules-liveFriendSoft)',
                  color: 'var(--c-modules-liveFriend)',
                }}
              >
                Live Voice
              </span>
            </div>
            <h3 className="text-xl font-extrabold mt-3.5" style={{ color: 'var(--c-text-primary)' }}>
              Live German Friend
            </h3>
            <p className="text-sm mt-1 flex-1" style={{ color: 'var(--c-text-secondary)' }}>
              Put on headphones and talk live in German with Lukas, Anna, Jonas, or Lea.
            </p>
            <span
              className="mt-5 inline-flex w-fit items-center rounded-xl px-4 py-2 text-xs font-extrabold text-white"
              style={{ backgroundColor: 'var(--c-modules-liveFriend)' }}
            >
              Start Conversation →
            </span>
          </button>

          <button
            type="button"
            onClick={() => onNavigate('lsrw')}
            className="text-left ui-card ui-card-interactive p-5 sm:p-6 cursor-pointer flex flex-col"
            style={{
              borderTop: '5px solid var(--c-modules-lsrw)',
              borderColor: 'var(--c-modules-lsrwBorder)',
            }}
          >
            <div className="flex items-center justify-between gap-2">
              <div
                className="flex h-11 w-11 items-center justify-center rounded-xl text-2xl"
                style={{ backgroundColor: 'var(--c-modules-lsrwSoft)' }}
              >
                🎯
              </div>
              <span
                className="rounded-full px-3 py-1 text-[11px] font-extrabold uppercase tracking-wide"
                style={{
                  backgroundColor: 'var(--c-brand-primarySoft)',
                  color: 'var(--c-brand-germanBlack)',
                  border: '1px solid var(--c-brand-primaryBorder)',
                }}
              >
                LSRW Exam Studio
              </span>
            </div>
            <h3 className="text-xl font-extrabold mt-3.5" style={{ color: 'var(--c-text-primary)' }}>
              Practice for Exam (LSRW)
            </h3>
            <p className="text-sm mt-1 flex-1" style={{ color: 'var(--c-text-secondary)' }}>
              Practice single or combined topics across Lesen, Schreiben, Hören, and Sprechen.
            </p>
            <span
              className="mt-5 inline-flex w-fit items-center rounded-xl px-4 py-2 text-xs font-extrabold text-white"
              style={{ backgroundColor: 'var(--c-brand-germanBlack)' }}
            >
              Enter Exam Studio →
            </span>
          </button>
        </div>
      </div>

      {/* TIER 2 — Secondary modules on desktop (single merged Quizzes module!) */}
      <div className="hidden md:block space-y-2.5">
        <div
          className="text-[11px] font-extrabold uppercase tracking-[0.12em]"
          style={{ color: 'var(--c-text-muted)' }}
        >
          Tools & Quizzes
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          {SECONDARY_CARDS.map((card) => (
            <button
              key={card.id}
              type="button"
              onClick={() => onNavigate(card.id)}
              className="text-left ui-card ui-card-interactive p-4 cursor-pointer flex flex-col"
              style={{
                borderTop: `3.5px solid ${card.accentVar}`,
                borderColor: card.borderVar,
              }}
            >
              <div className="flex items-center gap-3">
                <div
                  className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-xl"
                  style={{ backgroundColor: card.softVar }}
                >
                  {card.icon}
                </div>
                <h3 className="font-extrabold text-base" style={{ color: 'var(--c-text-primary)' }}>
                  {card.title}
                </h3>
              </div>
              <p className="text-xs mt-2.5 leading-relaxed flex-1" style={{ color: 'var(--c-text-secondary)' }}>
                {card.desc}
              </p>
              <span className="mt-3 text-xs font-bold" style={{ color: card.accentVar }}>
                Open →
              </span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
