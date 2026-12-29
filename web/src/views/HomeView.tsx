import type { PublicUser, ViewId } from '../types';

const LSRW_STREAMLIT_URL = 'https://deutsch-b1.streamlit.app/?view=lsrw&mod=hub';

export function HomeView({
  user,
  onNavigate,
}: {
  user: PublicUser;
  onNavigate: (view: ViewId) => void;
}) {
  return (
    <div className="space-y-5">
      {/* Desktop welcome strip; intentionally flat & hidden on mobile */}
      <div className="hidden md:block rounded-2xl bg-slate-900 px-6 py-5 text-white">
        <h2 className="text-xl font-extrabold">
          Willkommen, {user.name} {user.avatar}
        </h2>
        <p className="text-sm text-slate-300 mt-1">
          Instant B1 practice — quizzes, checklist, grammar chart, and live German voice calls.
        </p>
      </div>

      {/* Primary pair (shown on both mobile and desktop) */}
      <div className="grid gap-4 md:grid-cols-2">
        <button
          type="button"
          onClick={() => onNavigate('live_friend')}
          className="text-left rounded-2xl border border-indigo-200 bg-white p-5 hover:border-indigo-400 transition cursor-pointer"
        >
          <span className="inline-block rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700">
            LIVE VOICE
          </span>
          <h3 className="text-lg font-extrabold text-slate-900 mt-2">
            🎙️ Live German Friend
          </h3>
          <p className="text-sm text-slate-600 mt-1">
            Put on headphones and talk live in German with Lukas, Anna, Jonas, or Lea.
          </p>
          <span className="mt-4 inline-block text-sm font-bold text-indigo-700">
            Start Conversation →
          </span>
        </button>

        <a
          href={LSRW_STREAMLIT_URL}
          target="_blank"
          rel="noreferrer"
          className="block rounded-2xl border border-blue-200 bg-white p-5 hover:border-blue-400 transition"
        >
          <span className="inline-block rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-bold text-blue-700">
            PHASE 2 COMING HERE
          </span>
          <h3 className="text-lg font-extrabold text-slate-900 mt-2">
            🎯 Practice for Exam (LSRW)
          </h3>
          <p className="text-sm text-slate-600 mt-1">
            Practice single or combined topics across Lesen, Schreiben, Hören, and Sprechen.
          </p>
          <span className="mt-4 inline-block text-sm font-bold text-blue-700">
            Open Exam Studio ↗
          </span>
        </a>
      </div>

      {/* Desktop extra cards (mobile accesses these via the flat left Menu drawer) */}
      <div className="hidden md:grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <button
          type="button"
          onClick={() => onNavigate('pronoun_quiz')}
          className="text-left rounded-xl border border-slate-200 bg-white p-4 hover:border-blue-400 transition cursor-pointer"
        >
          <div className="text-xl mb-1">🎯</div>
          <h3 className="font-bold text-slate-900">Pronoun Quiz</h3>
          <p className="text-xs text-slate-600 mt-1">
            Instant B1 Possessivartikel drills with 50s timer & leaderboard.
          </p>
        </button>

        <button
          type="button"
          onClick={() => onNavigate('gender_quiz')}
          className="text-left rounded-xl border border-slate-200 bg-white p-4 hover:border-emerald-400 transition cursor-pointer"
        >
          <div className="text-xl mb-1">🏷️</div>
          <h3 className="font-bold text-slate-900">Gender Quiz</h3>
          <p className="text-xs text-slate-600 mt-1">
            522 Goethe B1 nouns — der / die / das with plural & meanings.
          </p>
        </button>

        <button
          type="button"
          onClick={() => onNavigate('checklist')}
          className="text-left rounded-xl border border-slate-200 bg-white p-4 hover:border-amber-400 transition cursor-pointer"
        >
          <div className="text-xl mb-1">📋</div>
          <h3 className="font-bold text-slate-900">Topics Checklist</h3>
          <p className="text-xs text-slate-600 mt-1">
            Track 110 Goethe B1 topics with instant sync.
          </p>
        </button>

        <button
          type="button"
          onClick={() => onNavigate('chart')}
          className="text-left rounded-xl border border-slate-200 bg-white p-4 hover:border-purple-400 transition cursor-pointer"
        >
          <div className="text-xl mb-1">📚</div>
          <h3 className="font-bold text-slate-900">Grammar Chart</h3>
          <p className="text-xs text-slate-600 mt-1">
            Quick color-coded Possessivartikel case reference.
          </p>
        </button>
      </div>
    </div>
  );
}
