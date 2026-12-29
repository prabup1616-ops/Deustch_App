import { useEffect, useMemo, useRef, useState } from 'react';
import { api, loadDataJson } from '../api';
import { FlagButton } from '../components/FlagButton';
import type { SyllabusData } from '../types';

type ModKey = 'reading' | 'writing' | 'listening_easy' | 'listening_real' | 'speaking';

interface ReadingData {
  paragraph1?: { title?: string; text?: string };
  fill_in_blanks?: { id: number; sentence: string; options: string[]; answer: string; explanation_de?: string }[];
  mcq?: { id: number; question: string; options: string[]; answer: string; explanation_de?: string }[];
}

interface WritingPrompt {
  type?: string;
  scenario_de?: string;
  instructions_de?: string;
  leitpunkte?: string[];
  word_count?: number;
  example_greeting?: string;
  register?: string;
}

interface ListeningEasyData {
  items?: { id: number; sentence_de: string; question_de: string; options: string[]; answer: string; explanation_de?: string }[];
}

interface ListeningRealData {
  title?: string;
  full_audio_text?: string;
  questions?: { id: number; question_de: string; options: string[]; answer: string; explanation_de?: string }[];
}

interface SpeakingCard {
  id: number;
  topic_de: string;
  hint_de: string;
  grammar_focus: string;
}

function speakDe(text: string, rate = 0.95) {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = 'de-DE';
  u.rate = rate;
  const voices = window.speechSynthesis.getVoices();
  const deVoice = voices.find((v) => v.lang.toLowerCase().startsWith('de'));
  if (deVoice) u.voice = deVoice;
  window.speechSynthesis.speak(u);
}

export function LsrwView() {
  const [topics, setTopics] = useState<string[]>([]);
  const [cachedMap, setCachedMap] = useState<Record<string, string[]>>({});
  const [syllabusOpts, setSyllabusOpts] = useState<string[]>([]);
  const [customInput, setCustomInput] = useState('');
  const [pickTopic, setPickTopic] = useState('');
  const [ownApiKey, setOwnApiKey] = useState('');
  const [activeMod, setActiveMod] = useState<ModKey | 'history'>('reading');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // Module payloads
  const [reading, setReading] = useState<ReadingData | null>(null);
  const [readingAnswers, setReadingAnswers] = useState<Record<string, string>>({});
  const [readingChecked, setReadingChecked] = useState(false);

  const [writing, setWriting] = useState<WritingPrompt | null>(null);
  const [writingText, setWritingText] = useState('');
  const [writingFeedback, setWritingFeedback] = useState('');
  const [writingScore, setWritingScore] = useState<number | null>(null);

  const [listenEasy, setListenEasy] = useState<ListeningEasyData | null>(null);
  const [listenReal, setListenReal] = useState<ListeningRealData | null>(null);
  const [listenAnswers, setListenAnswers] = useState<Record<string, string>>({});
  const [listenChecked, setListenChecked] = useState(false);

  const [cards, setCards] = useState<SpeakingCard[]>([]);
  const [selCard, setSelCard] = useState<SpeakingCard | null>(null);
  const [speakText, setSpeakText] = useState('');
  const [speakFeedback, setSpeakFeedback] = useState('');
  const [speakScore, setSpeakScore] = useState<number | null>(null);
  const [recording, setRecording] = useState(false);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const [history, setHistory] = useState<
    Array<{ id: number; module: string; topic: string; score: number; total: number; feedback: string; created_at: string }>
  >([]);

  useEffect(() => {
    api
      .lsrwTopics()
      .then((res) => {
        setTopics(res.topics);
        setCachedMap(res.cached);
      })
      .catch(() => {});
    loadDataJson<SyllabusData>('b1_syllabus.json')
      .then((syl) => {
        const seen = new Set<string>();
        const list: string[] = [];
        for (const p of syl.parts) {
          for (const c of p.categories) {
            for (const t of c.topics) {
              const v = t.lsrw_topic || t.label;
              if (v && !seen.has(v)) {
                seen.add(v);
                list.push(v);
              }
            }
          }
        }
        setSyllabusOpts(list);
      })
      .catch(() => {});
  }, []);

  const topicKey = useMemo(() => topics.join(', ').toLowerCase(), [topics]);
  const cachedMods = useMemo(() => new Set(cachedMap[topicKey] || []), [cachedMap, topicKey]);

  async function addTopic(raw: string) {
    const clean = raw.trim();
    if (!clean) return;
    if (topics.some((t) => t.toLowerCase() === clean.toLowerCase())) {
      setCustomInput('');
      return;
    }
    setTopics((prev) => [...prev, clean]);
    setCustomInput('');
    setPickTopic('');
    api.addLsrwTopic(clean).catch(() => {});
  }

  async function removeTopic(t: string) {
    setTopics((prev) => prev.filter((x) => x !== t));
    api.removeLsrwTopic(t).catch(() => {});
  }

  async function loadModule(mod: ModKey, force = false) {
    if (topics.length === 0) {
      setError('Add or pick at least one grammar topic first.');
      return;
    }
    setError('');
    setLoading(true);
    setActiveMod(mod);
    try {
      const res = await api.generateLsrw({
        module: mod,
        topics,
        force,
        apiKey: ownApiKey.trim() || undefined,
      });
      if (mod === 'reading') {
        setReading(res.data as ReadingData);
        setReadingAnswers({});
        setReadingChecked(false);
      } else if (mod === 'writing') {
        setWriting(res.data as WritingPrompt);
        setWritingText('');
        setWritingFeedback('');
        setWritingScore(null);
      } else if (mod === 'listening_easy') {
        setListenEasy(res.data as ListeningEasyData);
        setListenAnswers({});
        setListenChecked(false);
      } else if (mod === 'listening_real') {
        setListenReal(res.data as ListeningRealData);
        setListenAnswers({});
        setListenChecked(false);
      } else if (mod === 'speaking') {
        const list = Array.isArray(res.data) ? (res.data as SpeakingCard[]) : [];
        setCards(list);
        setSelCard(list[0] || null);
        setSpeakFeedback('');
        setSpeakScore(null);
        setSpeakText('');
        setAudioBlob(null);
      }
      setCachedMap((prev) => ({
        ...prev,
        [topicKey]: Array.from(new Set([...(prev[topicKey] || []), mod])),
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load exercise.');
    } finally {
      setLoading(false);
    }
  }

  async function openHistory() {
    setActiveMod('history');
    setError('');
    try {
      const res = await api.lsrwSubmissions();
      setHistory(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load history.');
    }
  }

  function gradeReading() {
    if (!reading) return;
    const blanks = reading.fill_in_blanks || [];
    const mcqs = reading.mcq || [];
    let score = 0;
    blanks.forEach((q, i) => {
      if (readingAnswers[`b_${i}`] === q.answer) score++;
    });
    mcqs.forEach((q, i) => {
      if (readingAnswers[`m_${i}`] === q.answer) score++;
    });
    const total = blanks.length + mcqs.length;
    setReadingChecked(true);
    api
      .saveLsrwSubmission({
        module: 'reading',
        topic: topics.join(', '),
        score,
        total: total || 10,
      })
      .catch(() => {});
  }

  function gradeListening(kind: 'listening_easy' | 'listening_real') {
    const qs =
      kind === 'listening_easy' ? listenEasy?.items || [] : listenReal?.questions || [];
    let score = 0;
    qs.forEach((q, i) => {
      if (listenAnswers[`l_${i}`] === q.answer) score++;
    });
    setListenChecked(true);
    api
      .saveLsrwSubmission({
        module: kind,
        topic: topics.join(', '),
        score,
        total: qs.length || 5,
      })
      .catch(() => {});
  }

  async function submitWriting() {
    if (!writing) return;
    setError('');
    setLoading(true);
    try {
      const res = await api.evaluateWriting({
        promptData: writing,
        userText: writingText,
        topics,
        apiKey: ownApiKey.trim() || undefined,
      });
      setWritingFeedback(res.feedback);
      setWritingScore(res.score);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Grading failed.');
    } finally {
      setLoading(false);
    }
  }

  async function toggleRecord() {
    if (recording && recorderRef.current) {
      recorderRef.current.stop();
      setRecording(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      chunksRef.current = [];
      rec.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      rec.onstop = () => {
        setAudioBlob(new Blob(chunksRef.current, { type: rec.mimeType || 'audio/webm' }));
        stream.getTracks().forEach((t) => t.stop());
      };
      rec.start();
      recorderRef.current = rec;
      setRecording(true);
    } catch {
      setError('Microphone permission denied — you can type your answer below instead.');
    }
  }

  async function submitSpeaking() {
    if (!selCard) return;
    setError('');
    setLoading(true);
    try {
      let audioBase64 = '';
      let audioMime = '';
      if (audioBlob) {
        audioMime = audioBlob.type || 'audio/webm';
        const buf = await audioBlob.arrayBuffer();
        const bytes = new Uint8Array(buf);
        let bin = '';
        for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
        audioBase64 = btoa(bin);
      }
      const res = await api.evaluateSpeaking({
        topic: selCard.topic_de,
        grammarFocus: selCard.grammar_focus,
        typedText: speakText.trim() || undefined,
        audioBase64: audioBase64 || undefined,
        audioMime: audioMime || undefined,
        apiKey: ownApiKey.trim() || undefined,
      });
      setSpeakFeedback(res.feedback);
      setSpeakScore(res.score);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Speaking evaluation failed.');
    } finally {
      setLoading(false);
    }
  }

  const wordCount = writingText.trim() ? writingText.trim().split(/\s+/).length : 0;

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-extrabold" style={{ color: 'var(--c-text-primary)' }}>
          🎯 Practice for Exam (LSRW)
        </h2>
        <p className="text-xs" style={{ color: 'var(--c-text-secondary)' }}>
          100% German Goethe B1 practice — Lesen, Schreiben, Hören & Sprechen (cached in SQL for instant reload).
        </p>
      </div>

      {/* Topic Selector */}
      <div className="ui-card p-4 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          {topics.length === 0 ? (
            <span className="text-xs" style={{ color: 'var(--c-text-muted)' }}>
              No topics added yet — type a topic or pick from the B1 syllabus below.
            </span>
          ) : (
            topics.map((t) => (
              <span
                key={t}
                className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold"
                style={{
                  backgroundColor: 'var(--c-modules-lsrwSoft)',
                  borderColor: 'var(--c-modules-lsrwBorder)',
                  color: 'var(--c-modules-lsrw)',
                }}
              >
                {t}
                <button
                  type="button"
                  onClick={() => removeTopic(t)}
                  aria-label={`Remove ${t}`}
                  className="hover:text-rose-600 cursor-pointer font-bold"
                >
                  ×
                </button>
              </span>
            ))
          )}
        </div>

        <div className="grid gap-2 sm:grid-cols-[1fr_auto_1fr_auto]">
          <input
            type="text"
            value={customInput}
            onChange={(e) => setCustomInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && addTopic(customInput)}
            placeholder="Type any topic (e.g. Konjunktiv II)..."
            className="rounded-lg px-3 py-2 text-sm ui-input"
          />
          <button
            type="button"
            onClick={() => addTopic(customInput)}
            className="btn-primary px-4 py-2 text-xs cursor-pointer"
          >
            + Add
          </button>
          <select
            value={pickTopic}
            onChange={(e) => {
              setPickTopic(e.target.value);
              if (e.target.value) addTopic(e.target.value);
            }}
            aria-label="Pick from B1 syllabus"
            className="rounded-lg px-3 py-2 text-xs"
          >
            <option value="">Or pick B1 syllabus topic...</option>
            {syllabusOpts.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
          <input
            type="password"
            value={ownApiKey}
            onChange={(e) => setOwnApiKey(e.target.value)}
            placeholder="Own Gemini key (optional)"
            className="rounded-lg px-3 py-2 text-xs ui-input"
          />
        </div>
      </div>

      {/* Module Tabs */}
      <div className="flex flex-wrap gap-2">
        {(
          [
            ['reading', '📖 Lesen'],
            ['writing', '✍️ Schreiben'],
            ['listening_easy', '🎧 Hören (Easy)'],
            ['listening_real', '📻 Hören (Exam)'],
            ['speaking', '🗣️ Sprechen'],
          ] as [ModKey, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => loadModule(key, false)}
            disabled={loading}
            className="rounded-xl border px-3.5 py-2 text-xs font-bold transition cursor-pointer disabled:opacity-60"
            style={
              activeMod === key
                ? {
                    backgroundColor: 'var(--c-brand-primary)',
                    borderColor: 'var(--c-brand-primary)',
                    color: '#ffffff',
                  }
                : {
                    backgroundColor: 'var(--c-surface-card)',
                    borderColor: 'var(--c-surface-border)',
                    color: 'var(--c-text-primary)',
                  }
            }
          >
            {label} {cachedMods.has(key) ? '⚡' : ''}
          </button>
        ))}
        <button
          type="button"
          onClick={openHistory}
          className="rounded-xl border px-3.5 py-2 text-xs font-bold cursor-pointer"
          style={
            activeMod === 'history'
              ? {
                  backgroundColor: 'var(--c-text-primary)',
                  borderColor: 'var(--c-text-primary)',
                  color: '#ffffff',
                }
              : {
                  backgroundColor: 'var(--c-surface-card)',
                  borderColor: 'var(--c-surface-border)',
                  color: 'var(--c-text-secondary)',
                }
          }
        >
          📜 History
        </button>
      </div>

      {error && (
        <div
          className="rounded-xl border px-4 py-2.5 text-xs font-medium"
          style={{
            backgroundColor: 'var(--c-status-dangerSoft)',
            borderColor: 'var(--c-status-danger)',
            color: 'var(--c-status-danger)',
          }}
        >
          {error}
        </div>
      )}

      {loading && (
        <div className="ui-card p-6 text-center text-sm" style={{ color: 'var(--c-text-secondary)' }}>
          ⏳ Generating German B1 exercise...
        </div>
      )}

      {/* READING */}
      {!loading && activeMod === 'reading' && reading && (
        <div className="ui-card p-5 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-lg font-extrabold">{reading.paragraph1?.title || 'Lesetext'}</h3>
            <button
              type="button"
              onClick={() => loadModule('reading', true)}
              className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold cursor-pointer hover:bg-slate-50"
            >
              🔄 New Scenario
            </button>
          </div>
          <p className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 text-sm leading-relaxed text-slate-800">
            {reading.paragraph1?.text}
          </p>

          {(reading.fill_in_blanks || []).length > 0 && (
            <div className="space-y-3">
              <h4 className="font-bold text-sm">Teil A: Lückentext</h4>
              {reading.fill_in_blanks!.map((q, i) => (
                <div key={q.id || i} className="rounded-xl border border-slate-200 p-3.5 space-y-2">
                  <p className="text-sm font-medium">
                    {i + 1}. {q.sentence}
                  </p>
                  <div className="grid gap-1.5 sm:grid-cols-2">
                    {q.options.map((opt) => {
                      const picked = readingAnswers[`b_${i}`] === opt;
                      const isAns = opt === q.answer;
                      const bg = readingChecked
                        ? isAns
                          ? 'bg-emerald-50 border-emerald-500 font-semibold'
                          : picked
                            ? 'bg-rose-50 border-rose-400'
                            : 'bg-white border-slate-200'
                        : picked
                          ? 'bg-blue-50 border-blue-500 font-semibold'
                          : 'bg-white border-slate-200';
                      return (
                        <button
                          key={opt}
                          type="button"
                          disabled={readingChecked}
                          onClick={() => setReadingAnswers((p) => ({ ...p, [`b_${i}`]: opt }))}
                          className={`rounded-lg border px-3 py-2 text-left text-xs cursor-pointer ${bg}`}
                        >
                          {opt}
                        </button>
                      );
                    })}
                  </div>
                  {readingChecked && q.explanation_de && (
                    <p className="text-xs text-slate-600">{q.explanation_de}</p>
                  )}
                </div>
              ))}
            </div>
          )}

          {(reading.mcq || []).length > 0 && (
            <div className="space-y-3">
              <h4 className="font-bold text-sm">Teil B: Leseverstehen (MCQ)</h4>
              {reading.mcq!.map((q, i) => (
                <div key={q.id || i} className="rounded-xl border border-slate-200 p-3.5 space-y-2">
                  <p className="text-sm font-medium">
                    {i + 1}. {q.question}
                  </p>
                  <div className="grid gap-1.5 sm:grid-cols-2">
                    {q.options.map((opt) => {
                      const picked = readingAnswers[`m_${i}`] === opt;
                      const isAns = opt === q.answer;
                      const bg = readingChecked
                        ? isAns
                          ? 'bg-emerald-50 border-emerald-500 font-semibold'
                          : picked
                            ? 'bg-rose-50 border-rose-400'
                            : 'bg-white border-slate-200'
                        : picked
                          ? 'bg-blue-50 border-blue-500 font-semibold'
                          : 'bg-white border-slate-200';
                      return (
                        <button
                          key={opt}
                          type="button"
                          disabled={readingChecked}
                          onClick={() => setReadingAnswers((p) => ({ ...p, [`m_${i}`]: opt }))}
                          className={`rounded-lg border px-3 py-2 text-left text-xs cursor-pointer ${bg}`}
                        >
                          {opt}
                        </button>
                      );
                    })}
                  </div>
                  {readingChecked && q.explanation_de && (
                    <p className="text-xs text-slate-600">{q.explanation_de}</p>
                  )}
                </div>
              ))}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2">
            <FlagButton
              module="reading"
              topic={topics.join(', ')}
              preview={reading.paragraph1?.title || 'Lesen'}
            />
            {!readingChecked ? (
              <button
                type="button"
                onClick={gradeReading}
                className="btn-primary px-6 py-2.5 text-sm cursor-pointer"
              >
                Antworten prüfen
              </button>
            ) : (
              <span className="text-sm font-bold text-emerald-700">
                Score:{' '}
                {(reading.fill_in_blanks || []).filter((q, i) => readingAnswers[`b_${i}`] === q.answer).length +
                  (reading.mcq || []).filter((q, i) => readingAnswers[`m_${i}`] === q.answer).length}{' '}
                / {(reading.fill_in_blanks || []).length + (reading.mcq || []).length}
              </span>
            )}
          </div>
        </div>
      )}

      {/* WRITING */}
      {!loading && activeMod === 'writing' && writing && (
        <div className="ui-card p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-lg font-extrabold">{writing.type || 'Schreibaufgabe'}</h3>
            <button
              type="button"
              onClick={() => loadModule('writing', true)}
              className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold cursor-pointer"
            >
              🔄 New Task
            </button>
          </div>
          <p className="text-sm text-slate-800">{writing.scenario_de}</p>
          <p className="text-xs text-slate-600">{writing.instructions_de}</p>
          {(writing.leitpunkte || []).length > 0 && (
            <ul className="list-disc pl-5 text-xs text-slate-700 space-y-1">
              {writing.leitpunkte!.map((pt) => (
                <li key={pt}>{pt}</li>
              ))}
            </ul>
          )}
          <textarea
            rows={7}
            value={writingText}
            onChange={(e) => setWritingText(e.target.value)}
            placeholder={writing.example_greeting || 'Schreiben Sie Ihren Text auf Deutsch...'}
            className="w-full rounded-xl p-3.5 text-sm ui-input"
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-3 text-xs text-slate-500">
              <span>
                Words: <strong>{wordCount}</strong> / ~{writing.word_count || 80}
              </span>
              <FlagButton
                module="writing"
                topic={topics.join(', ')}
                preview={writing.scenario_de || 'Writing task'}
              />
            </div>
            <button
              type="button"
              onClick={submitWriting}
              disabled={loading || writingText.trim().length < 10}
              className="btn-primary px-6 py-2.5 text-sm cursor-pointer disabled:opacity-50"
            >
              KI-Korrektur starten
            </button>
          </div>
          {writingFeedback && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm whitespace-pre-wrap text-slate-900">
              {writingScore !== null && (
                <div className="mb-2 text-base font-extrabold text-emerald-800">
                  Ergebnis: {writingScore} / 10 Punkte
                </div>
              )}
              {writingFeedback}
            </div>
          )}
        </div>
      )}

      {/* LISTENING EASY */}
      {!loading && activeMod === 'listening_easy' && listenEasy && (
        <div className="ui-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-extrabold">🎧 Hören (Easy — 5 Sätze)</h3>
            <button
              type="button"
              onClick={() => loadModule('listening_easy', true)}
              className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold cursor-pointer"
            >
              🔄 New Set
            </button>
          </div>
          {(listenEasy.items || []).map((q, i) => (
            <div key={q.id || i} className="rounded-xl border border-slate-200 p-3.5 space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => speakDe(q.sentence_de, 1.0)}
                  className="rounded-lg bg-blue-50 border border-blue-200 px-3 py-1 text-xs font-bold text-blue-800 cursor-pointer"
                >
                  ▶ Play
                </button>
                <button
                  type="button"
                  onClick={() => speakDe(q.sentence_de, 0.78)}
                  className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-1 text-xs font-semibold text-slate-700 cursor-pointer"
                >
                  🐢 Slow
                </button>
              </div>
              <p className="text-sm font-medium">
                {i + 1}. {q.question_de}
              </p>
              <div className="grid gap-1.5 sm:grid-cols-2">
                {q.options.map((opt) => {
                  const picked = listenAnswers[`l_${i}`] === opt;
                  const isAns = opt === q.answer;
                  const bg = listenChecked
                    ? isAns
                      ? 'bg-emerald-50 border-emerald-500 font-semibold'
                      : picked
                        ? 'bg-rose-50 border-rose-400'
                        : 'bg-white border-slate-200'
                    : picked
                      ? 'bg-blue-50 border-blue-500 font-semibold'
                      : 'bg-white border-slate-200';
                  return (
                    <button
                      key={opt}
                      type="button"
                      disabled={listenChecked}
                      onClick={() => setListenAnswers((p) => ({ ...p, [`l_${i}`]: opt }))}
                      className={`rounded-lg border px-3 py-2 text-left text-xs cursor-pointer ${bg}`}
                    >
                      {opt}
                    </button>
                  );
                })}
              </div>
              {listenChecked && (
                <p className="text-xs text-slate-600">
                  <em>{q.sentence_de}</em> — {q.explanation_de}
                </p>
              )}
            </div>
          ))}
          {!listenChecked && (
            <button
              type="button"
              onClick={() => gradeListening('listening_easy')}
              className="btn-primary px-6 py-2.5 text-sm cursor-pointer"
            >
              Antworten prüfen
            </button>
          )}
        </div>
      )}

      {/* LISTENING REAL */}
      {!loading && activeMod === 'listening_real' && listenReal && (
        <div className="ui-card p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-lg font-extrabold">{listenReal.title || 'Hörprüfung Teil 1'}</h3>
            <button
              type="button"
              onClick={() => loadModule('listening_real', true)}
              className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold cursor-pointer"
            >
              🔄 New Audio
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => speakDe(listenReal.full_audio_text || '', 0.96)}
              className="btn-primary px-4 py-2 text-xs cursor-pointer"
            >
              ▶ Play Audio (DE)
            </button>
            <button
              type="button"
              onClick={() => speakDe(listenReal.full_audio_text || '', 0.78)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold cursor-pointer"
            >
              🐢 Slow (0.8x)
            </button>
            <button
              type="button"
              onClick={() => window.speechSynthesis?.cancel()}
              className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold cursor-pointer"
            >
              ⏹ Stop
            </button>
          </div>
          {(listenReal.questions || []).map((q, i) => (
            <div key={q.id || i} className="rounded-xl border border-slate-200 p-3.5 space-y-2">
              <p className="text-sm font-medium">
                {i + 1}. {q.question_de}
              </p>
              <div className="grid gap-1.5 sm:grid-cols-2">
                {q.options.map((opt) => {
                  const picked = listenAnswers[`l_${i}`] === opt;
                  const isAns = opt === q.answer;
                  const bg = listenChecked
                    ? isAns
                      ? 'bg-emerald-50 border-emerald-500 font-semibold'
                      : picked
                        ? 'bg-rose-50 border-rose-400'
                        : 'bg-white border-slate-200'
                    : picked
                      ? 'bg-blue-50 border-blue-500 font-semibold'
                      : 'bg-white border-slate-200';
                  return (
                    <button
                      key={opt}
                      type="button"
                      disabled={listenChecked}
                      onClick={() => setListenAnswers((p) => ({ ...p, [`l_${i}`]: opt }))}
                      className={`rounded-lg border px-3 py-2 text-left text-xs cursor-pointer ${bg}`}
                    >
                      {opt}
                    </button>
                  );
                })}
              </div>
              {listenChecked && q.explanation_de && (
                <p className="text-xs text-slate-600">{q.explanation_de}</p>
              )}
            </div>
          ))}
          {listenChecked && (
            <p className="rounded-xl bg-slate-50 border border-slate-200 p-3 text-xs text-slate-700">
              <strong>Transkript:</strong> {listenReal.full_audio_text}
            </p>
          )}
          {!listenChecked && (
            <button
              type="button"
              onClick={() => gradeListening('listening_real')}
              className="btn-primary px-6 py-2.5 text-sm cursor-pointer"
            >
              Antworten prüfen
            </button>
          )}
        </div>
      )}

      {/* SPEAKING */}
      {!loading && activeMod === 'speaking' && cards.length > 0 && (
        <div className="ui-card p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-lg font-extrabold">🗣️ Sprechen — Themenkarten</h3>
            <button
              type="button"
              onClick={() => loadModule('speaking', true)}
              className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold cursor-pointer"
            >
              🔄 New Cards
            </button>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {cards.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => {
                  setSelCard(c);
                  setSpeakFeedback('');
                  setSpeakScore(null);
                  setAudioBlob(null);
                }}
                className="rounded-xl border-2 p-3 text-left text-xs font-bold cursor-pointer transition"
                style={
                  selCard?.id === c.id
                    ? {
                        borderColor: 'var(--c-modules-liveFriend)',
                        backgroundColor: 'var(--c-modules-liveFriendSoft)',
                        color: 'var(--c-modules-liveFriend)',
                      }
                    : { borderColor: 'var(--c-surface-border)', backgroundColor: '#ffffff' }
                }
              >
                {c.topic_de}
              </button>
            ))}
          </div>

          {selCard && (
            <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-4 space-y-3">
              <div className="font-extrabold text-indigo-950">{selCard.topic_de}</div>
              <p className="text-sm text-indigo-900">{selCard.hint_de}</p>
              <p className="text-xs text-indigo-700">Fokus: {selCard.grammar_focus}</p>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={toggleRecord}
                  className={`rounded-xl px-4 py-2 text-xs font-bold text-white cursor-pointer ${
                    recording ? 'bg-rose-600' : 'bg-indigo-600'
                  }`}
                >
                  {recording ? '⏹ Stop Recording' : '🎙️ Record Answer'}
                </button>
                {audioBlob && (
                  <span className="text-xs font-semibold text-emerald-700">
                    ✅ Audio ready ({Math.round(audioBlob.size / 1024)} KB)
                  </span>
                )}
              </div>
              <textarea
                rows={4}
                value={speakText}
                onChange={(e) => setSpeakText(e.target.value)}
                placeholder="Or type what you would say in German..."
                className="w-full rounded-xl p-3 text-sm ui-input"
              />
              <button
                type="button"
                onClick={submitSpeaking}
                disabled={loading || (!audioBlob && !speakText.trim())}
                className="btn-primary px-6 py-2.5 text-sm cursor-pointer disabled:opacity-50"
              >
                Bewertung starten
              </button>
              {speakFeedback && (
                <div className="rounded-xl border border-emerald-200 bg-white p-4 text-sm whitespace-pre-wrap text-slate-900">
                  {speakScore !== null && (
                    <div className="mb-2 text-base font-extrabold text-emerald-800">
                      Ergebnis: {speakScore} / 10 Punkte
                    </div>
                  )}
                  {speakFeedback}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* HISTORY */}
      {activeMod === 'history' && (
        <div className="ui-card p-5 space-y-3">
          <h3 className="text-lg font-extrabold">📜 Recent LSRW Submissions</h3>
          {history.length === 0 ? (
            <p className="text-xs text-slate-500">No submissions recorded yet.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {history.map((h) => (
                <div key={h.id} className="py-3 space-y-1">
                  <div className="flex flex-wrap justify-between gap-2 text-xs">
                    <span className="font-bold uppercase text-blue-700">
                      {h.module} · {h.topic || 'General'}
                    </span>
                    <span className="font-bold">
                      {h.score}/{h.total} · {String(h.created_at).slice(0, 10)}
                    </span>
                  </div>
                  {h.feedback && (
                    <details className="text-xs text-slate-600">
                      <summary className="cursor-pointer font-semibold">Show feedback</summary>
                      <p className="mt-1 whitespace-pre-wrap">{h.feedback}</p>
                    </details>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
