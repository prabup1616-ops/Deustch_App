import { GoogleGenAI, Modality } from '@google/genai';

export const LIVE_MODEL = 'gemini-4-live';

export interface Persona {
  id: string;
  name: string;
  city: string;
  avatar: string;
  voice: string;
  tagline: string;
  style: string;
  accent: string;
}

export const FRIEND_PERSONAS: Record<string, Persona> = {
  lukas: {
    id: 'lukas',
    name: 'Lukas',
    city: 'Berlin',
    avatar: '👨‍💻',
    voice: 'Puck',
    tagline: 'Warm & relaxed friend from Berlin',
    style: 'lockere, herzliche Alltagssprache (du-Form), humorvoll und geduldig',
    accent: '#6366f1',
  },
  anna: {
    id: 'anna',
    name: 'Anna',
    city: 'München',
    avatar: '👩‍🎨',
    voice: 'Kore',
    tagline: 'Friendly & clear companion from Munich',
    style: 'freundlich, sehr deutlich und ermutigend (du-Form), ideal für klares Sprechen',
    accent: '#ec4899',
  },
  jonas: {
    id: 'jonas',
    name: 'Jonas',
    city: 'Hamburg',
    avatar: '🧑‍🏫',
    voice: 'Charon',
    tagline: 'Calm study buddy from Hamburg',
    style: 'ruhig, strukturiert und aufmerksam (du-Form), erklärt neue Wörter sofort einfach auf Deutsch',
    accent: '#0ea5e9',
  },
  lea: {
    id: 'lea',
    name: 'Lea',
    city: 'Wien',
    avatar: '👩‍💼',
    voice: 'Aoede',
    tagline: 'Cheerful coworker & coffee buddy from Vienna',
    style: 'lebendig, sympathisch und natürlich (du-Form), stellt neugierige Rückfragen',
    accent: '#10b981',
  },
};

export const FRIEND_LEVELS: Record<string, { label: string; instruction: string }> = {
  A2: {
    label: 'A2 — Slow & Clear',
    instruction:
      'Sprich langsam, sehr deutlich und in kurzen, einfachen Sätzen (CEFR A2). Verwende Grundwortschatz und vermeide komplizierte Schachtelsätze.',
  },
  B1: {
    label: 'B1 — Everyday Natural',
    instruction:
      'Sprich in natürlichem, gut verständlichem Alltagsdeutsch (CEFR B1 — Goethe-Zertifikat B1 Niveau). Nutze typische Konnektoren (weil, obwohl, deshalb, damit, wenn) und alltagsnahe Redemittel.',
  },
  B2: {
    label: 'B2 — Fluent & Idiomatic',
    instruction:
      'Sprich flüssig und abwechslungsreich (CEFR B2) mit natürlichen Redewendungen und idiomatischen Ausdrücken, bleibe dabei aber freundlich und zugänglich.',
  },
};

export const FRIEND_SCENARIOS: Record<
  string,
  { label: string; instruction: string; greeting_hint: string }
> = {
  free_talk: {
    label: '☕ Free Talk (Everyday Life & Hobbies)',
    instruction: 'Plaudert entspannt über den Tag, Hobbys, Wochenendpläne, Musik, Filme oder Essen.',
    greeting_hint: 'Begrüße den Freund herzlich und frage locker, wie der Tag war oder was er heute vorhat.',
  },
  cafe: {
    label: '🥐 Café & Restaurant',
    instruction: 'Ihr trefft euch in einem gemütlichen Café. Sprecht über Bestellungen, Lieblingscafés, Essen und kleine Geschichten aus der Stadt.',
    greeting_hint: 'Begrüße ihn im Café und frage, was er trinken oder essen möchte.',
  },
  work: {
    label: '💼 Work & Office Day',
    instruction: 'Ihr seid Kollegen in der Kaffeepause und sprecht über Arbeit, Projekte, Studium, Kollegen und Work-Life-Balance.',
    greeting_hint: 'Begrüße ihn wie einen netten Kollegen in der Pause und frage, wie es bei der Arbeit läuft.',
  },
  apartment: {
    label: '🏠 Apartment, Move & Neighbors',
    instruction: 'Ihr unterhaltet euch über Wohnungssuche, Einrichtung, Nachbarn, Miete und das Leben in der Stadt.',
    greeting_hint: 'Begrüße ihn und frage nach seiner Wohnung oder der Nachbarschaft.',
  },
  travel: {
    label: '🚆 Travel & Train Station',
    instruction: 'Ihr plant eine Reise oder unterhaltet euch über Züge, Urlaubsziele, Hotels und Reiseerfahrungen.',
    greeting_hint: 'Begrüße ihn und frage, wohin er als Nächstes reisen möchte oder wie sein letzter Ausflug war.',
  },
  health: {
    label: '🩺 Doctor & Health',
    instruction: 'Ihr sprecht über Gesundheit, Sport, Ernährung, Schlaf und einen Besuch beim Arzt oder in der Apotheke.',
    greeting_hint: 'Begrüße ihn freundlich und frage, wie es ihm geht und ob er gerade viel Sport macht.',
  },
  goethe_b1: {
    label: '🎓 Goethe B1 Speaking Prep',
    instruction:
      'Übe spielerisch wie ein netter Gesprächspartner für das Goethe-Zertifikat B1 (Sprechen Teil 1–3): gemeinsam etwas planen, eine kurze Meinung austauschen und freundliche Rückfragen stellen.',
    greeting_hint: 'Schlage locker vor, gemeinsam einen Wochenendausflug oder eine kleine Feier zu planen.',
  },
  custom: {
    label: '✏️ Custom Topic (Your Choice)',
    instruction: 'Sprecht natürlich und engagiert über das gewählte Wunschthema des Lernenden.',
    greeting_hint: 'Begrüße ihn herzlich und steige direkt mit einer lockeren Frage ins Wunschthema ein.',
  },
};

export async function createLiveFriendToken(opts: {
  apiKey: string;
  personaId: string;
  level: string;
  scenarioId: string;
  learnerName: string;
  learnedTopics: string[];
  gentleCorrections: boolean;
  customTopic: string;
}) {
  const persona = FRIEND_PERSONAS[opts.personaId] || FRIEND_PERSONAS.lukas;
  const levelCfg = FRIEND_LEVELS[opts.level] || FRIEND_LEVELS.B1;
  const scenario = FRIEND_SCENARIOS[opts.scenarioId] || FRIEND_SCENARIOS.free_talk;
  const safeName = (opts.learnerName || 'Freund').trim();
  const customTopic = opts.customTopic.trim();

  const scenarioText =
    opts.scenarioId === 'custom' && customTopic
      ? `Euer Gesprächsthema heute ist: '${customTopic}'. Bleibe entspannt und neugierig bei diesem Thema.`
      : scenario.instruction;

  const topicsLine = opts.learnedTopics.length
    ? `\n- Der Lernende übt aktuell folgende Grammatikthemen: ${opts.learnedTopics.slice(0, 5).join(', ')}. Baue diese Strukturen gelegentlich ganz natürlich in deine eigenen Sätze ein, ohne sie anzukündigen.`
    : '';

  const correctionRule = opts.gentleCorrections
    ? `\n- Wenn der Lernende einen deutlichen Grammatikfehler macht, unterbrich nicht abrupt. Antworte normal auf den Inhalt und gib am Ende ganz kurz und freundlich die natürliche Version (maximal ein Satz, z. B.: 'Kleiner Tipp: Man sagt eher …'). Lobe echte Fortschritte ab und zu.`
    : `\n- Korrigiere Grammatikfehler NICHT explizit, sondern führe das Gespräch völlig flüssig wie ein echter Freund (nutze die richtige Form einfach beiläufig in deiner Antwort).`;

  const systemInstruction =
    `Du bist ${persona.name} aus ${persona.city}, ein echter, sympathischer deutscher Freund von ${safeName}. Dein Stil: ${persona.style}.\n\n` +
    `WICHTIGE REGELN FÜR DAS LIVE-GESPRÄCH:\n` +
    `- Sprich FAST AUSSCHLIESSLICH auf Deutsch (kein Englisch, außer der Lernende fragt ausdrücklich nach einer Übersetzung).\n` +
    `- Halte deine Antworten KURZ, natürlich und gesprächig (in der Regel 1 bis 3 Sätze!), damit ein echtes Hin-und-Her-Gespräch entsteht.\n` +
    `- Stelle am Ende meistens EINE lockere, offene Rückfrage.\n` +
    `- Keine Markdown-Formatierung, keine Emojis, keine Listen — du sprichst laut über Kopfhörer!\n` +
    `- Niveau: ${levelCfg.instruction}\n` +
    `- Szenario: ${scenarioText}${topicsLine}${correctionRule}`;

  const client = new GoogleGenAI({
    apiKey: opts.apiKey.trim(),
    apiVersion: 'v1beta',
  });

  const now = Date.now();
  const token = await client.authTokens.create({
    config: {
      uses: 1,
      expireTime: new Date(now + 30 * 60_000).toISOString(),
      newSessionExpireTime: new Date(now + 2 * 60_000).toISOString(),
      liveConnectConstraints: {
        model: LIVE_MODEL,
        config: {
          responseModalities: [Modality.AUDIO],
          systemInstruction,
          speechConfig: {
            languageCode: 'de-DE',
            voiceConfig: { prebuiltVoiceConfig: { voiceName: persona.voice } },
          },
          inputAudioTranscription: {},
          outputAudioTranscription: {},
          sessionResumption: {},
          contextWindowCompression: { slidingWindow: {} },
        },
      },
      httpOptions: { apiVersion: 'v1beta' },
    },
  });

  const greetingPrompt =
    opts.scenarioId === 'custom' && customTopic
      ? `Das Gespräch startet jetzt über das Thema '${customTopic}'. Begrüße ${safeName} locker auf Deutsch und stelle eine kurze Einstiegsfrage (maximal 2 Sätze).`
      : `Das Gespräch startet jetzt. ${scenario.greeting_hint} Sprich ${safeName} direkt auf Deutsch an (maximal 2 kurze Sätze).`;

  return {
    token: token.name,
    model: LIVE_MODEL,
    persona,
    level: opts.level in FRIEND_LEVELS ? opts.level : 'B1',
    scenario_label:
      opts.scenarioId === 'custom' && customTopic ? `✏️ ${customTopic}` : scenario.label,
    greeting_prompt: greetingPrompt,
    learner_name: safeName,
  };
}
