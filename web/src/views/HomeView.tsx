import type { PublicUser, ViewId } from '../types';

const LSRW_STREAMLIT_URL = 'https://deutsch-b1.streamlit.app/?view=lsrw&mod=hub';

const EXTRA_CARDS: {
  id: ViewId;
  icon: string;
  title: string;
  desc: string;
  accentVar: string;
  softVar: string;
}[] = [
  {
    id: 'pronoun_quiz',
    icon: '🎯',
    title: 'Pronoun Quiz',
    desc: 'Instant B1 Possessivartikel drills with 50s timer & leaderboard.',
    accentVar: 'var(--c-modules-pronoun)',
    softVar: 'var(--c-modules-pronounSoft)',
  },
  {
    id: 'gender_quiz',
    icon: '🏷️',
    title: 'Gender Quiz',
    desc: '522 Goethe B1 nouns — der / die / das with plural & meanings.',
    accentVar: 'var(--c-modules-gender)',
    softVar: 'var(--c-modules-genderSoft)',
  },
  {
    id: 'checklist',
    icon: '📋',
    title: 'Topics Checklist',
    desc: 'Track 110 Goethe B1 topics with instant sync.',
    accentVar: 'var(--c-modules-checklist)',
    softVar: 'var(--c-modules-checklistSoft)',
  },
  {
    id: 'chart',
    icon: '📚',
    title: 'Grammar Chart',
    desc: 'Quick color-coded Possessivartikel case reference.',
    accentVar: 'var(--c-modules-chart)',
    softVar: 'var(--c-modules-chartSoft)',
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
    <div className="space-y-5">
      {/* Desktop welcome banner; flat & hidden on mobile */}
      <div className="hidden md:block rounded-2xl hero-banner px-6 py-5 shadow-sm">
        <h2 className="text-xl font-extrabold">
          Willkommen, {user.name} {user.avatar}
        </h2>
        <p className="text-sm text-blue-100 mt-1">
          Instant B1 practice — quizzes, checklist, grammar chart, and live German voice calls.
        </p>
      </div>

      {/* Primary pair (shown on both mobile and desktop) */}
      <div className="grid gap-4 md:grid-cols-2">
        <button
          type="button"
          onClick={() => onNavigate('live_friend')}
          className="text-left ui-card ui-card-interactive p-5 cursor-pointer"
          style={{ borderTop: '4px solid var(--c-modules-liveFriend)' }}
        >
          <span
            className="inline-block rounded-full px-2.5 py-0.5 text-[11px] font-bold"
            style={{
              backgroundColor: 'var(--c-modules-liveFriendSoft)',
              color: 'var(--c-modules-liveFriend)',
            }}
          >
            LIVE VOICE
          </span>
          <h3 className="text-lg font-extrabold mt-2.5" style={{ color: 'var(--c-text-primary)' }}>
            🎙️ Live German Friend
          </h3>
          <p className="text-sm mt-1" style={{ color: 'var(--c-text-secondary)' }}>
            Put on headphones and talk live in German with Lukas, Anna, Jonas, or Lea.
          </p>
          <span
            className="mt-4 inline-block text-sm font-bold"
            style={{ color: 'var(--c-modules-liveFriend)' }}
          >
            Start Conversation →
          </span>
        </button>

        <a
          href={LSRW_STREAMLIT_URL}
          target="_blank"
          rel="noreferrer"
          className="block ui-card ui-card-interactive p-5"
          style={{ borderTop: '4px solid var(--c-modules-lsrw)' }}
        >
          <span
            className="inline-block rounded-full px-2.5 py-0.5 text-[11px] font-bold"
            style={{
              backgroundColor: 'var(--c-modules-lsrwSoft)',
              color: 'var(--c-modules-lsrw)',
            }}
          >
            EXAM STUDIO (LSRW)
          </span>
          <h3 className="text-lg font-extrabold mt-2.5" style={{ color: 'var(--c-text-primary)' }}>
            🎯 Practice for Exam (LSRW)
          </h3>
          <p className="text-sm mt-1" style={{ color: 'var(--c-text-secondary)' }}>
            Practice single or combined topics across Lesen, Schreiben, Hören, and Sprechen.
          </p>
          <span
            className="mt-4 inline-block text-sm font-bold"
            style={{ color: 'var(--c-modules-lsrw)' }}
          >
            Open Exam Studio ↗
          </span>
        </a>
      </div>

      {/* Desktop extra cards (mobile accesses these via the flat left Menu drawer) */}
      <div className="hidden md:grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {EXTRA_CARDS.map((card) => (
          <button
            key={card.id}
            type="button"
            onClick={() => onNavigate(card.id)}
            className="text-left ui-card ui-card-interactive p-4 cursor-pointer"
            style={{ borderTop: `3px solid ${card.accentVar}` }}
          >
            <div
              className="mb-2.5 inline-flex h-10 w-10 items-center justify-center rounded-xl text-xl"
              style={{ backgroundColor: card.softVar }}
            >
              {card.icon}
            </div>
            <h3 className="font-bold" style={{ color: 'var(--c-text-primary)' }}>
              {card.title}
            </h3>
            <p className="text-xs mt-1" style={{ color: 'var(--c-text-secondary)' }}>
              {card.desc}
            </p>
          </button>
        ))}
      </div>
    </div>
  );
}
