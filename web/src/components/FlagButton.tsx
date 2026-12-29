import { useState } from 'react';
import { api } from '../api';

export function FlagButton({
  module,
  topic,
  preview,
}: {
  module: string;
  topic: string;
  preview: string;
}) {
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState('');
  const [status, setStatus] = useState<'idle' | 'saving' | 'sent' | 'err'>('idle');

  if (status === 'sent') {
    return <span className="text-xs font-medium text-emerald-700">Flagged for review</span>;
  }

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="text-xs font-medium text-slate-500 hover:text-rose-600 transition cursor-pointer"
      >
        Report an issue
      </button>
    );
  }

  async function submit() {
    setStatus('saving');
    try {
      await api.flagQuestion(module, topic, preview, note);
      setStatus('sent');
    } catch {
      setStatus('err');
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2 mt-2">
      <input
        type="text"
        value={note}
        onChange={(e) => setNote(e.target.value)}
        placeholder="What looks wrong? (optional)"
        className="flex-1 min-w-[180px] rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
      />
      <button
        type="button"
        disabled={status === 'saving'}
        onClick={submit}
        className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700 cursor-pointer disabled:opacity-50"
      >
        {status === 'saving' ? 'Sending...' : 'Send'}
      </button>
      <button
        type="button"
        onClick={() => {
          setOpen(false);
          setStatus('idle');
        }}
        className="text-xs text-slate-500 hover:text-slate-700 cursor-pointer"
      >
        Cancel
      </button>
      {status === 'err' && <span className="text-xs text-rose-600">Failed to send.</span>}
    </div>
  );
}
