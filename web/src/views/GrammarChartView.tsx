const ROWS: {
  kasus: string;
  bg: string;
  rowBg: string;
  entries: [string, string, string, string, string, boolean?][];
}[] = [
  {
    kasus: 'Nominativ',
    bg: 'bg-slate-200',
    rowBg: 'bg-slate-50',
    entries: [
      ['ich', 'mein', 'meine', 'mein', 'meine'],
      ['du', 'dein', 'deine', 'dein', 'deine'],
      ['wir', 'unser', 'unsere', 'unser', 'unsere'],
    ],
  },
  {
    kasus: 'Akkusativ',
    bg: 'bg-orange-200',
    rowBg: 'bg-orange-50',
    entries: [
      ['ich', 'meinen', 'meine', 'mein', 'meine', true],
      ['du', 'deinen', 'deine', 'dein', 'deine', true],
      ['wir', 'unseren', 'unsere', 'unser', 'unsere', true],
    ],
  },
  {
    kasus: 'Dativ',
    bg: 'bg-pink-200',
    rowBg: 'bg-pink-50',
    entries: [
      ['ich', 'meinem', 'meiner', 'meinem', 'meinen (+n)', true],
      ['du', 'deinem', 'deiner', 'deinem', 'deinen (+n)'],
      ['wir', 'unserem', 'unserer', 'unserem', 'unseren (+n)'],
    ],
  },
  {
    kasus: 'Genitiv',
    bg: 'bg-emerald-200',
    rowBg: 'bg-emerald-50',
    entries: [
      ['ich', 'meines (+s)', 'meiner', 'meines (+s)', 'meiner', true],
      ['du', 'deines (+s)', 'deiner', 'deines (+s)', 'deiner'],
      ['wir', 'unseres (+s)', 'unserer', 'unseres (+s)', 'unserer'],
    ],
  },
];

export function GrammarChartView() {
  return (
    <div className="space-y-3">
      <div>
        <h2 className="text-xl font-extrabold text-slate-900">📚 Possessivartikel Chart</h2>
        <p className="text-xs text-slate-500">Quick case & gender reference across all 4 German cases.</p>
      </div>
      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white">
        <table className="w-full border-collapse text-center text-xs sm:text-sm">
          <thead>
            <tr className="bg-slate-900 text-white">
              <th className="p-3 border border-slate-700">Kasus</th>
              <th className="p-3 border border-slate-700">Pronomen</th>
              <th className="p-3 border border-slate-700 bg-blue-900">Maskulin (der)</th>
              <th className="p-3 border border-slate-700 bg-pink-800">Feminin (die)</th>
              <th className="p-3 border border-slate-700 bg-emerald-800">Neutrum (das)</th>
              <th className="p-3 border border-slate-700 bg-violet-800">Plural (die)</th>
            </tr>
          </thead>
          <tbody>
            {ROWS.map((group) =>
              group.entries.map(([pron, m, f, n, pl, bold], i) => (
                <tr key={`${group.kasus}-${pron}`} className={i === 0 ? group.bg : group.rowBg}>
                  {i === 0 && (
                    <td rowSpan={3} className="p-2.5 border border-slate-300 font-extrabold">
                      {group.kasus}
                    </td>
                  )}
                  <td className="p-2.5 border border-slate-300 font-semibold">{pron}</td>
                  <td className={`p-2.5 border border-slate-300 ${bold ? 'font-bold' : ''}`}>{m}</td>
                  <td className={`p-2.5 border border-slate-300 ${bold ? 'font-bold' : ''}`}>{f}</td>
                  <td className={`p-2.5 border border-slate-300 ${bold ? 'font-bold' : ''}`}>{n}</td>
                  <td className={`p-2.5 border border-slate-300 ${bold ? 'font-bold' : ''}`}>{pl}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
