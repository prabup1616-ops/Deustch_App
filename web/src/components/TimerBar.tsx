export function TimerBar({ secondsLeft, totalSeconds }: { secondsLeft: number; totalSeconds: number }) {
  const pct = Math.max(0, Math.min(100, (secondsLeft / totalSeconds) * 100));
  const color =
    pct <= 25
      ? 'var(--c-status-danger, #e11d48)'
      : pct <= 50
        ? 'var(--c-brand-germanGold, #d97706)'
        : 'var(--c-status-success, #059669)';

  return (
    <div className="space-y-1">
      <div className="flex justify-end text-xs font-bold" style={{ color }}>
        {secondsLeft}s
      </div>
      <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200" role="progressbar" aria-valuenow={secondsLeft} aria-valuemin={0} aria-valuemax={totalSeconds}>
        <div
          className="h-full rounded-full transition-[width,background-color] duration-300 ease-linear"
          style={{ width: `${pct}%`, backgroundColor: color }}
        />
      </div>
    </div>
  );
}
