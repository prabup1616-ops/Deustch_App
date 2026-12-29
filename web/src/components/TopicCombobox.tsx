import { useMemo, useRef, useState } from 'react';

/** Single search + dropdown + custom-add input (replaces separate select & text fields). */
export function TopicCombobox({
  options,
  placeholder = 'Search B1 topic or type a new one...',
  value,
  onSelect,
  onChange,
  clearOnSelect = true,
}: {
  options: string[];
  placeholder?: string;
  value?: string;
  onSelect: (topic: string) => void;
  onChange?: (val: string) => void;
  clearOnSelect?: boolean;
}) {
  const [internal, setInternal] = useState('');
  const [open, setOpen] = useState(false);
  const blurTimer = useRef<number | null>(null);

  const query = value !== undefined ? value : internal;
  const setQuery = (v: string) => {
    if (onChange) onChange(v);
    if (value === undefined) setInternal(v);
  };

  const trimmed = query.trim();
  const filtered = useMemo(() => {
    const q = trimmed.toLowerCase();
    const list = q ? options.filter((o) => o.toLowerCase().includes(q)) : options;
    return list.slice(0, 12);
  }, [options, trimmed]);

  const hasExact = useMemo(
    () => trimmed.length > 0 && options.some((o) => o.toLowerCase() === trimmed.toLowerCase()),
    [options, trimmed]
  );

  function pick(topic: string) {
    const clean = topic.trim();
    if (!clean) return;
    onSelect(clean);
    if (clearOnSelect) setQuery('');
    setOpen(false);
  }

  return (
    <div className="relative flex-1 min-w-0">
      <div className="flex gap-2">
        <input
          type="text"
          role="combobox"
          aria-expanded={open}
          aria-autocomplete="list"
          value={query}
          onFocus={() => {
            if (blurTimer.current) window.clearTimeout(blurTimer.current);
            setOpen(true);
          }}
          onBlur={() => {
            // Allow option click before closing
            blurTimer.current = window.setTimeout(() => setOpen(false), 140);
          }}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && trimmed) {
              e.preventDefault();
              pick(filtered.length === 1 && !hasExact ? filtered[0] : trimmed);
            } else if (e.key === 'Escape') {
              setOpen(false);
            }
          }}
          placeholder={placeholder}
          className="w-full rounded-lg px-3 py-2 text-sm ui-input"
        />
        {clearOnSelect && (
          <button
            type="button"
            disabled={!trimmed}
            onMouseDown={(e) => {
              e.preventDefault();
              pick(trimmed);
            }}
            className="btn-primary shrink-0 px-4 py-2 text-xs cursor-pointer disabled:opacity-45"
          >
            + Add
          </button>
        )}
      </div>

      {open && (filtered.length > 0 || (trimmed && !hasExact)) && (
        <ul
          role="listbox"
          className="dropdown-panel absolute z-20 mt-1.5 max-h-60 w-full overflow-y-auto rounded-xl border bg-white shadow-xl"
          style={{ borderColor: 'var(--mod-border, var(--c-surface-border))' }}
        >
          {trimmed && !hasExact && (
            <li>
              <button
                type="button"
                onMouseDown={(e) => {
                  e.preventDefault();
                  pick(trimmed);
                }}
                className="flex w-full items-center gap-1.5 border-b border-slate-100 px-3 py-2.5 text-left text-xs font-bold cursor-pointer hover:opacity-90"
                style={{
                  backgroundColor: 'var(--mod-soft, var(--c-brand-primarySoft))',
                  color: 'var(--mod-accent, var(--c-brand-primary))',
                }}
              >
                <span>+ Add new topic:</span>
                <span className="truncate">"{trimmed}"</span>
              </button>
            </li>
          )}
          {filtered.map((opt) => (
            <li key={opt}>
              <button
                type="button"
                onMouseDown={(e) => {
                  e.preventDefault();
                  pick(opt);
                }}
                className="dropdown-option w-full px-3 py-2 text-left text-sm cursor-pointer"
                style={{ color: 'var(--c-text-primary)' }}
              >
                {opt}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
