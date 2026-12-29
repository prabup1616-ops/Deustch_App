import { GoogleGenAI } from '@google/genai';

// Ordered by measured live latency in src/ai_service.py
const CANDIDATE_MODELS = [
  'gemini-3.1-flash-lite',
  'gemini-4-hydrogen',
  'gemini-3.5-flash-lite',
  'gemini-3.5-flash',
];

const modelCooldown = new Map<string, number>();

async function callGemini(
  apiKey: string,
  contents: string | Array<{ text?: string; inlineData?: { mimeType: string; data: string } }>,
  systemInstruction: string,
  jsonMode = false
): Promise<string> {
  const client = new GoogleGenAI({ apiKey: apiKey.trim() });
  const now = Date.now();
  let ordered = CANDIDATE_MODELS.filter((m) => now >= (modelCooldown.get(m) || 0));
  if (ordered.length === 0) ordered = [...CANDIDATE_MODELS];

  let lastErr: unknown = null;
  for (const model of ordered) {
    try {
      const res = await client.models.generateContent({
        model,
        contents,
        config: {
          systemInstruction,
          ...(jsonMode ? { responseMimeType: 'application/json' } : {}),
        },
      });
      const text = res.text;
      if (text) {
        modelCooldown.delete(model);
        return text;
      }
    } catch (err) {
      lastErr = err;
      const msg = String(err).toLowerCase();
      if (/invalid api key|unauthenticated|api_key not valid/.test(msg)) throw err;
      if (/404|not found/.test(msg)) modelCooldown.set(model, Date.now() + 3600_000);
      else if (/429|503|unavailable|resource_exhausted/.test(msg)) {
        modelCooldown.set(model, Date.now() + 90_000);
      }
    }
  }
  throw lastErr || new Error('All Gemini models failed.');
}

function parseJson(raw: string): unknown {
  try {
    return JSON.parse(raw);
  } catch {
    const match = raw.match(/\{[\s\S]*\}/);
    if (match) return JSON.parse(match[0]);
    throw new Error('Could not parse AI JSON response.');
  }
}

function variationNote(topicsStr: string, exclude: string[], prior: string[]): string {
  const parts: string[] = [];
  if (exclude.length > 0) {
    parts.push(
      `WICHTIG (Abwechslung): Bereits gelöste Szenarien NICHT wiederholen:\n${exclude
        .slice(0, 4)
        .map((s) => `- ${s.slice(0, 70)}`)
        .join('\n')}`
    );
  }
  if (prior.length > 0) {
    parts.push(
      `Kumulative Wiederholung: Frühere Themen (${prior.slice(0, 4).join(', ')}) natürlich mit einbinden; Hauptthema ist ${topicsStr}.`
    );
  }
  return parts.join('\n\n');
}

export async function generateLsrwExercise(opts: {
  apiKey: string;
  module: 'reading' | 'writing' | 'listening_easy' | 'listening_real' | 'speaking';
  topics: string[];
  exclude?: string[];
  prior?: string[];
}): Promise<unknown> {
  const topicsStr = opts.topics.length ? opts.topics.join(', ') : 'allgemeine B1-Grammatik';
  const varNote = variationNote(topicsStr, opts.exclude || [], opts.prior || []);

  if (opts.module === 'reading') {
    const sys = `Du bist ein offizieller Prüfer für das Goethe-Zertifikat B1. Erstelle eine Leseübung AUSSCHLIESSLICH auf Deutsch. Themen: ${topicsStr}. Ausgabe als valides JSON.`;
    const usr = `Erstelle eine fokussierte B1-Leseübung als JSON:\n${varNote}\n{
  "paragraph1": { "title": "Deutscher Titel", "text": "Authentischer deutscher Lesetext (100-140 Wörter) mit: ${topicsStr}." },
  "fill_in_blanks": [{ "id": 1, "sentence": "Satz mit ___", "options": ["A","B","C","D"], "answer": "A", "topic_tested": "...", "explanation_de": "Kurze Erklärung auf Deutsch." }],
  "mcq": [{ "id": 1, "question": "Frage auf Deutsch", "options": ["A","B","C","D"], "answer": "A", "topic_tested": "...", "explanation_de": "Erklärung auf Deutsch." }]
}\nGeneriere EXAKT 5 fill_in_blanks und EXAKT 5 mcq Aufgaben. 100% Deutsch.`;
    return parseJson(await callGemini(opts.apiKey, usr, sys, true));
  }

  if (opts.module === 'writing') {
    const sys = `Du bist Prüfer für das Goethe-Zertifikat B1 (Schreiben). Erstelle eine Schreibaufgabe AUSSCHLIESSLICH auf Deutsch. Themen: ${topicsStr}. Valides JSON.`;
    const usr = `Erstelle eine B1-Schreibaufgabe als JSON:\n${varNote}\n{
  "type": "E-Mail oder Forumsbeitrag oder Beschwerdebrief",
  "scenario_de": "Beschreibung der Situation auf Deutsch",
  "instructions_de": "Arbeitsanweisungen auf Deutsch",
  "leitpunkte": ["Leitpunkt 1", "Leitpunkt 2", "Leitpunkt 3"],
  "word_count": 80,
  "topics_focus": ${JSON.stringify(opts.topics)},
  "example_greeting": "Liebe/r ... oder Sehr geehrte Damen und Herren,",
  "register": "informell oder formell"
}\n100% Deutsch.`;
    return parseJson(await callGemini(opts.apiKey, usr, sys, true));
  }

  if (opts.module === 'listening_easy') {
    const sys = `Du bist Prüfer für das Goethe-Zertifikat B1 (Hören). Erstelle eine Hörverstehensübung AUSSCHLIESSLICH auf Deutsch. Themen: ${topicsStr}. Valides JSON.`;
    const usr = `Erstelle eine Hörverstehensübung mit 5 Einzelsätzen als JSON:\n${varNote}\n{
  "items": [{ "id": 1, "sentence_de": "Natürlicher deutscher Satz (12-25 Wörter)", "question_de": "Frage zum Satz", "options": ["A","B","C","D"], "answer": "A", "topic_tested": "...", "explanation_de": "Erklärung auf Deutsch." }]
}\nEXAKT 5 Elemente. 100% Deutsch.`;
    return parseJson(await callGemini(opts.apiKey, usr, sys, true));
  }

  if (opts.module === 'listening_real') {
    const sys = `Du bist Prüfer für das Goethe-Zertifikat B1 (Hören). Erstelle einen realistischen Hörtext Teil 1 mit 5 MCQs AUSSCHLIESSLICH auf Deutsch. Themen: ${topicsStr}. Valides JSON.`;
    const usr = `Erstelle einen zusammenhängenden Prüfungshörtext mit 5 Fragen als JSON:\n${varNote}\n{
  "title": "Titel des Gesprächs oder der Durchsage",
  "full_audio_text": "Zusammenhängender deutscher Hörtext (120-150 Wörter, Dialog oder Durchsage) mit: ${topicsStr}.",
  "questions": [{ "id": 1, "question_de": "Frage zum Hörtext", "options": ["A","B","C","D"], "answer": "A", "explanation_de": "Kurze Erklärung auf Deutsch." }]
}\nEXAKT 5 Fragen. 100% Deutsch.`;
    return parseJson(await callGemini(opts.apiKey, usr, sys, true));
  }

  // speaking cards
  const sys = `Du bist Prüfer für das Goethe-Zertifikat B1 (Sprechen). Erstelle 8 Themenkarten AUSSCHLIESSLICH auf Deutsch. Valides JSON.`;
  const usr = `Erstelle 8 Sprechkarten als JSON:\n${varNote}\n{
  "cards": [{ "id": 1, "topic_de": "Deutsches Thema", "hint_de": "Kurzer Impuls (2-3 Sätze)", "grammar_focus": "Schwerpunkt aus: ${topicsStr}" }]
}\nGeneriere 8 Karten. 100% Deutsch.`;
  const parsed = parseJson(await callGemini(opts.apiKey, usr, sys, true)) as { cards?: unknown[] };
  return parsed.cards || [];
}

export async function evaluateWriting(opts: {
  apiKey: string;
  promptData: unknown;
  userText: string;
  topics: string[];
}): Promise<string> {
  const topicsStr = opts.topics.length ? opts.topics.join(', ') : 'allgemeine B1-Grammatik';
  const sys = `Du bist Prüfer für das Goethe-Zertifikat B1 (Schreiben). Bewerte den Text AUSSCHLIESSLICH auf Deutsch. Getestete Themen: ${topicsStr}. Benutze ❌ für Fehler und ✅ für gelungene Formulierungen. Vergib Punkte von 0 bis 10.`;
  const usr = `SCHREIBAUFGABE:\n${JSON.stringify(opts.promptData)}\n\nTEXT DES TEILNEHMERS:\n${opts.userText}\n\nErstelle eine Bewertung auf Deutsch:\n1. Gesamtpunktzahl: X / 10 Punkte\n2. Aufgabenbewältigung\n3. Grammatische Analyse (insbesondere zu ${topicsStr}): ❌ Fehler und ✅ Korrekturen\n4. Wortschatz und Kohärenz\n5. Gelungene Musterlösung (vollständiger B1-Text)`;
  return callGemini(opts.apiKey, usr, sys, false);
}

export async function evaluateSpeaking(opts: {
  apiKey: string;
  topic: string;
  grammarFocus: string;
  typedText?: string;
  audioBase64?: string;
  audioMime?: string;
}): Promise<string> {
  const sys = `Du bist Prüfer für das Goethe-Zertifikat B1 (Sprechen). Bewerte die mündliche Leistung AUSSCHLIESSLICH auf Deutsch. Thema: "${opts.topic}". Fokus: ${opts.grammarFocus}. Vergib Punkte von 0 bis 10. Nutze ❌ und ✅.`;
  const parts: Array<{ text?: string; inlineData?: { mimeType: string; data: string } }> = [
    { text: `Der Teilnehmer sprach zum Thema: ${opts.topic} (Fokus: ${opts.grammarFocus}).` },
  ];
  if (opts.audioBase64) {
    parts.push({
      inlineData: { mimeType: opts.audioMime || 'audio/webm', data: opts.audioBase64 },
    });
  } else if (opts.typedText) {
    parts.push({ text: `Teilnehmer sagte: ${opts.typedText}` });
  } else {
    return 'Keine Audio- oder Texteingabe empfangen.';
  }
  parts.push({
    text: `Erstelle eine Bewertung komplett auf Deutsch:\n1. Gesamtpunktzahl: X / 10 Punkte\n2. Transkription des Gesagten\n3. Grammatische Analyse (Fokus ${opts.grammarFocus}): ❌ und ✅\n4. Flüssigkeit, Aussprache und Wortschatz\n5. Deutsche Musterantwort (B1-Niveau)`,
  });
  return callGemini(opts.apiKey, parts, sys, false);
}

export function extractScoreOutOf10(feedback: string): number {
  const m =
    feedback.match(/Gesamtpunktzahl[^0-9]*([0-9]{1,2})\s*\/\s*10/i) ||
    feedback.match(/\b([0-9]{1,2})\s*\/\s*10\s*Punkte/i) ||
    feedback.match(/\b([0-9]{1,2})\s*\/\s*10\b/);
  if (!m) return 5;
  return Math.max(0, Math.min(10, Number.parseInt(m[1], 10)));
}

/** Checks if a custom topic is relevant to German language learning. Fails open on API errors. */
export async function isGermanLearningTopic(apiKey: string, topic: string): Promise<boolean> {
  const sys =
    'You are a strict topic validator for a German (Deutsch A1–B2 / Goethe B1) language learning app. ' +
    'Return ONLY JSON: {"valid": true} or {"valid": false}. ' +
    'Mark valid=true for German grammar, vocabulary themes, everyday conversation/exam topics (e.g., travel, housing, job interview, health, Passiv, Dativ, Konjunktiv II, Relativsätze, ordering food, shopping, media, environment, fake news). ' +
    'Mark valid=false for gibberish, random keyboard smashes, unrelated domains (coding, crypto, math homework, hacking, adult/spam/insults, celebrity gossip, asking general chatbot questions).';
  try {
    const raw = await callGemini(apiKey, `Topic: "${topic}"`, sys, true);
    const parsed = parseJson(raw) as { valid?: unknown };
    return Boolean(parsed?.valid);
  } catch {
    return true;
  }
}
