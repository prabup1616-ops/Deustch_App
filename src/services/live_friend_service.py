"""
Live German Friend Service.
Builds natural German conversation personas and mints short-lived,
server-constrained ephemeral session tokens for real-time voice conversations
on Gemini 4 Live (v1beta). Raw API keys are never exposed to the browser.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None
    types = None

LIVE_MODEL = "gemini-4-live"

FRIEND_PERSONAS: Dict[str, Dict[str, str]] = {
    "lukas": {
        "name": "Lukas",
        "city": "Berlin",
        "avatar": "👨‍💻",
        "voice": "Puck",
        "tagline": "Warm & relaxed friend from Berlin",
        "style": "lockere, herzliche Alltagssprache (du-Form), humorvoll und geduldig",
        "accent": "#6366f1",
    },
    "anna": {
        "name": "Anna",
        "city": "München",
        "avatar": "👩‍🎨",
        "voice": "Kore",
        "tagline": "Friendly & clear companion from Munich",
        "style": "freundlich, sehr deutlich und ermutigend (du-Form), ideal für klares Sprechen",
        "accent": "#ec4899",
    },
    "jonas": {
        "name": "Jonas",
        "city": "Hamburg",
        "avatar": "🧑‍🏫",
        "voice": "Charon",
        "tagline": "Calm study buddy from Hamburg",
        "style": "ruhig, strukturiert und aufmerksam (du-Form), erklärt neue Wörter sofort einfach auf Deutsch",
        "accent": "#0ea5e9",
    },
    "lea": {
        "name": "Lea",
        "city": "Wien",
        "avatar": "👩‍💼",
        "voice": "Aoede",
        "tagline": "Cheerful coworker & coffee buddy from Vienna",
        "style": "lebendig, sympathisch und natürlich (du-Form), stellt neugierige Rückfragen",
        "accent": "#10b981",
    },
}

FRIEND_LEVELS: Dict[str, Dict[str, str]] = {
    "A2": {
        "label": "A2 — Slow & Clear",
        "instruction": (
            "Sprich langsam, sehr deutlich und in kurzen, einfachen Sätzen (CEFR A2). "
            "Verwende Grundwortschatz und vermeide komplizierte Schachtelsätze."
        ),
    },
    "B1": {
        "label": "B1 — Everyday Natural",
        "instruction": (
            "Sprich in natürlichem, gut verständlichem Alltagsdeutsch (CEFR B1 — Goethe-Zertifikat B1 Niveau). "
            "Nutze typische Konnektoren (weil, obwohl, deshalb, damit, wenn) und alltagsnahe Redemittel."
        ),
    },
    "B2": {
        "label": "B2 — Fluent & Idiomatic",
        "instruction": (
            "Sprich flüssig und abwechslungsreich (CEFR B2) mit natürlichen Redewendungen "
            "und idiomatischen Ausdrücken, bleibe dabei aber freundlich und zugänglich."
        ),
    },
}

FRIEND_SCENARIOS: Dict[str, Dict[str, str]] = {
    "free_talk": {
        "label": "☕ Free Talk (Everyday Life & Hobbies)",
        "instruction": "Plaudert entspannt über den Tag, Hobbys, Wochenendpläne, Musik, Filme oder Essen.",
        "greeting_hint": "Begrüße den Freund herzlich und frage locker, wie der Tag war oder was er heute vorhat.",
    },
    "cafe": {
        "label": "🥐 Café & Restaurant",
        "instruction": "Ihr trefft euch in einem gemütlichen Café. Sprecht über Bestellungen, Lieblingscafés, Essen und kleine Geschichten aus der Stadt.",
        "greeting_hint": "Begrüße ihn im Café und frage, was er trinken oder essen möchte.",
    },
    "work": {
        "label": "💼 Work & Office Day",
        "instruction": "Ihr seid Kollegen in der Kaffeepause und sprecht über Arbeit, Projekte, Studium, Kollegen und Work-Life-Balance.",
        "greeting_hint": "Begrüße ihn wie einen netten Kollegen in der Pause und frage, wie es bei der Arbeit läuft.",
    },
    "apartment": {
        "label": "🏠 Apartment, Move & Neighbors",
        "instruction": "Ihr unterhaltet euch über Wohnungssuche, Einrichtung, Nachbarn, Miete und das Leben in der Stadt.",
        "greeting_hint": "Begrüße ihn und frage nach seiner Wohnung oder der Nachbarschaft.",
    },
    "travel": {
        "label": "🚆 Travel & Train Station",
        "instruction": "Ihr plant eine Reise oder unterhaltet euch über Züge, Urlaubsziele, Hotels und Reiseerfahrungen.",
        "greeting_hint": "Begrüße ihn und frage, wohin er als Nächstes reisen möchte oder wie sein letzter Ausflug war.",
    },
    "health": {
        "label": "🩺 Doctor & Health",
        "instruction": "Ihr sprecht über Gesundheit, Sport, Ernährung, Schlaf und einen Besuch beim Arzt oder in der Apotheke.",
        "greeting_hint": "Begrüße ihn freundlich und frage, wie es ihm geht und ob er gerade viel Sport macht.",
    },
    "goethe_b1": {
        "label": "🎓 Goethe B1 Speaking Prep",
        "instruction": (
            "Übe spielerisch wie ein netter Gesprächspartner für das Goethe-Zertifikat B1 (Sprechen Teil 1–3): "
            "gemeinsam etwas planen, eine kurze Meinung austauschen und freundliche Rückfragen stellen."
        ),
        "greeting_hint": "Schlage locker vor, gemeinsam einen Wochenendausflug oder eine kleine Feier zu planen.",
    },
    "custom": {
        "label": "✏️ Custom Topic (Your Choice)",
        "instruction": "Sprecht natürlich und engagiert über das gewählte Wunschthema des Lernenden.",
        "greeting_hint": "Begrüße ihn herzlich und steige direkt mit einer lockeren Frage ins Wunschthema ein.",
    },
}


def build_friend_system_prompt(
    persona_id: str,
    level: str = "B1",
    scenario_id: str = "free_talk",
    learner_name: str = "Freund",
    learned_topics: Optional[List[str]] = None,
    gentle_corrections: bool = True,
    custom_topic: str = "",
) -> str:
    """Builds a natural, low-latency German voice friend system instruction."""
    persona = FRIEND_PERSONAS.get(persona_id, FRIEND_PERSONAS["lukas"])
    level_cfg = FRIEND_LEVELS.get(level, FRIEND_LEVELS["B1"])
    scenario = FRIEND_SCENARIOS.get(scenario_id, FRIEND_SCENARIOS["free_talk"])

    safe_name = (learner_name or "Freund").strip()
    scenario_text = scenario["instruction"]
    if scenario_id == "custom" and custom_topic.strip():
        scenario_text = f"Euer Gesprächsthema heute ist: '{custom_topic.strip()}'. Bleibe entspannt und neugierig bei diesem Thema."

    topics_line = ""
    if learned_topics:
        cleaned = [str(t).strip() for t in learned_topics if str(t).strip()][:5]
        if cleaned:
            topics_line = (
                f"\n- Der Lernende übt aktuell folgende Grammatikthemen: {', '.join(cleaned)}. "
                "Baue diese Strukturen gelegentlich ganz natürlich in deine eigenen Sätze ein, ohne sie anzukündigen."
            )

    if gentle_corrections:
        correction_rule = (
            "\n- Wenn der Lernende einen deutlichen Grammatikfehler macht, unterbrich nicht abrupt. "
            "Antworte normal auf den Inhalt und gib am Ende ganz kurz und freundlich die natürliche Version "
            "(maximal ein Satz, z. B.: 'Kleiner Tipp: Man sagt eher …'). Lobe echte Fortschritte ab und zu."
        )
    else:
        correction_rule = (
            "\n- Korrigiere Grammatikfehler NICHT explizit, sondern führe das Gespräch völlig flüssig "
            "wie ein echter Freund (nutze die richtige Form einfach beiläufig in deiner Antwort)."
        )

    return (
        f"Du bist {persona['name']} aus {persona['city']}, ein echter, sympathischer deutscher Freund von {safe_name}. "
        f"Dein Stil: {persona['style']}.\n\n"
        "WICHTIGE REGELN FÜR DAS LIVE-GESPRÄCH:\n"
        "- Sprich FAST AUSSCHLIESSLICH auf Deutsch (kein Englisch, außer der Lernende fragt ausdrücklich nach einer Übersetzung).\n"
        "- Halte deine Antworten KURZ, natürlich und gesprächig (in der Regel 1 bis 3 Sätze!), "
        "damit ein echtes Hin-und-Her-Gespräch entsteht.\n"
        "- Stelle am Ende meistens EINE lockere, offene Rückfrage.\n"
        "- Keine Markdown-Formatierung, keine Emojis, keine Listen — du sprichst laut über Kopfhörer!\n"
        f"- Niveau: {level_cfg['instruction']}\n"
        f"- Szenario: {scenario_text}"
        f"{topics_line}"
        f"{correction_rule}"
    )


def create_live_friend_session_token(
    api_key: str,
    persona_id: str = "lukas",
    level: str = "B1",
    scenario_id: str = "free_talk",
    learner_name: str = "Freund",
    learned_topics: Optional[List[str]] = None,
    gentle_corrections: bool = True,
    custom_topic: str = "",
) -> Dict[str, Any]:
    """
    Mints a short-lived ephemeral token (v1beta) locked to gemini-4-live
    with server-side persona instructions, voice selection, transcription,
    session resumption, and context window compression.
    """
    if not api_key or not api_key.strip():
        raise ValueError("A Gemini API key is required to start a voice conversation.")
    if genai is None or types is None:
        raise ImportError("google-genai SDK is not installed.")

    persona = FRIEND_PERSONAS.get(persona_id, FRIEND_PERSONAS["lukas"])
    scenario = FRIEND_SCENARIOS.get(scenario_id, FRIEND_SCENARIOS["free_talk"])
    system_prompt = build_friend_system_prompt(
        persona_id=persona_id,
        level=level,
        scenario_id=scenario_id,
        learner_name=learner_name,
        learned_topics=learned_topics,
        gentle_corrections=gentle_corrections,
        custom_topic=custom_topic,
    )

    client = genai.Client(api_key=api_key.strip(), http_options={"api_version": "v1beta"})
    now = datetime.now(tz=timezone.utc)

    live_config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=system_prompt,
        speech_config=types.SpeechConfig(
            language_code="de-DE",
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                    voice_name=persona["voice"]
                )
            ),
        ),
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        session_resumption=types.SessionResumptionConfig(),
        context_window_compression=types.ContextWindowCompressionConfig(
            sliding_window=types.SlidingWindow()
        ),
    )

    token = client.auth_tokens.create(
        config=types.CreateAuthTokenConfig(
            uses=1,
            expire_time=now + timedelta(minutes=30),
            new_session_expire_time=now + timedelta(minutes=2),
            live_connect_constraints=types.LiveConnectConstraints(
                model=LIVE_MODEL,
                config=live_config,
            ),
        )
    )

    greeting_text = (
        f"Das Gespräch startet jetzt. {scenario['greeting_hint']} "
        f"Sprich {learner_name or 'den Freund'} direkt auf Deutsch an (maximal 2 kurze Sätze)."
    )
    if scenario_id == "custom" and custom_topic.strip():
        greeting_text = (
            f"Das Gespräch startet jetzt über das Thema '{custom_topic.strip()}'. "
            f"Begrüße {learner_name or 'den Freund'} locker auf Deutsch und stelle eine kurze Einstiegsfrage (maximal 2 Sätze)."
        )

    return {
        "token": token.name,
        "model": LIVE_MODEL,
        "persona": persona,
        "level": level,
        "scenario_label": (
            f"✏️ {custom_topic.strip()}"
            if scenario_id == "custom" and custom_topic.strip()
            else scenario["label"]
        ),
        "greeting_prompt": greeting_text,
        "learner_name": learner_name or "You",
    }
