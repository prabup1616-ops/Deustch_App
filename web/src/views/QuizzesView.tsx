import { useState } from 'react';
import type { PublicUser } from '../types';
import { PronounQuizView } from './PronounQuizView';
import { GenderQuizView } from './GenderQuizView';

type QuizKind = 'pronoun' | 'gender';

export function QuizzesView({ user }: { user: PublicUser }) {
  const [selected, setSelected] = useState<QuizKind>('pronoun');

  return (
    <div className="space-y-5">
      <div className="ui-card p-5 flex flex-col items-center text-center gap-3">
        <div>
          <h2 className="text-xl font-extrabold">🧠 Quizzes</h2>
          <p className="text-xs mt-0.5" style={{ color: 'var(--c-text-secondary)' }}>
            Choose a quiz below — Pronoun Quiz (Possessivartikel) or Gender Quiz (der / die / das).
          </p>
        </div>

        <label className="flex flex-col items-center gap-1.5 w-full max-w-xs">
          <span className="text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--c-text-muted)' }}>
            Quiz Type
          </span>
          <select
            value={selected}
            onChange={(e) => setSelected(e.target.value as QuizKind)}
            aria-label="Select quiz"
            className="w-full rounded-xl px-4 py-2.5 text-sm font-bold text-center"
          >
            <option value="pronoun">📝 Pronoun Quiz (Possessivartikel)</option>
            <option value="gender">🏷️ Gender Quiz (der / die / das)</option>
          </select>
        </label>
      </div>

      <div key={selected} className="view-enter">
        {selected === 'pronoun' ? (
          <PronounQuizView user={user} />
        ) : (
          <GenderQuizView user={user} />
        )}
      </div>
    </div>
  );
}
