"""
Storage manager for German B1 Daily Duel.
Supports dynamic player names (written by players, not predefined).
Handles daily attempts, score normalization / averaging across multiple attempts,
all-time leaderboards, email notification settings, and cumulative LSRW topic tracking.
"""

import json
import os
from datetime import datetime, date
from typing import Dict, Any, List

try:
    from src.db import (
        is_db_connected,
        init_db,
        db_save_player,
        db_get_players,
        db_save_attempt,
        db_get_attempts,
        db_add_learned_topic,
        db_get_learned_topics,
        db_save_repo_questions,
        db_get_repo_questions,
        db_get_all_community_topics,
        db_save_lsrw_submission,
        db_get_lsrw_submissions,
        db_clear_lsrw_submissions
    )
    if is_db_connected():
        init_db()
except Exception:
    def is_db_connected():
        return False

try:
    from src.config import DATA_FILE
except Exception:
    _root = os.path.dirname(os.path.abspath(__file__))
    _data_cand = os.path.join(_root, "data", "duel_data.json")
    DATA_FILE = _data_cand if os.path.exists(_data_cand) else os.path.join(_root, "duel_data.json")

DEFAULT_SETTINGS = {
    "smtp_server": "smtp.gmail.com",
    "smtp_port": 587,
    "smtp_user": "",
    "smtp_pass": "",
    "email_notifications_enabled": False,
    "gemini_api_key": ""
}


def load_data() -> Dict[str, Any]:
    if not os.path.exists(DATA_FILE):
        initial_data = {
            "players": {},
            "settings": DEFAULT_SETTINGS,
            "attempts": []
        }
        save_data(initial_data)
        return initial_data
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if "players" not in data or not isinstance(data["players"], dict):
                data["players"] = {}
            if "settings" not in data:
                data["settings"] = DEFAULT_SETTINGS
            if "attempts" not in data:
                data["attempts"] = []
            return data
    except Exception:
        return {
            "players": {},
            "settings": DEFAULT_SETTINGS,
            "attempts": []
        }


def save_data(data: Dict[str, Any]) -> None:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_or_create_player(name: str, avatar: str = "🦁", email: str = "") -> Dict[str, Any]:
    """
    Registers or fetches a player profile case-insensitively by name.
    """
    clean_name = name.strip()
    if not clean_name:
        clean_name = "Player"

    player_id = clean_name.lower().replace(" ", "_")

    data = load_data()
    if "players" not in data:
        data["players"] = {}

    # Case-insensitive lookup among existing registered players
    matched_id = None
    for pid, p in data["players"].items():
        if pid.lower() == player_id or p.get("name", "").strip().lower() == clean_name.lower():
            matched_id = pid
            break

    if matched_id is None:
        data["players"][player_id] = {
            "id": player_id,
            "name": clean_name,
            "avatar": avatar,
            "email": email.strip()
        }
        matched_id = player_id
    else:
        # Update avatar or email if provided
        if avatar:
            data["players"][matched_id]["avatar"] = avatar
        if email:
            data["players"][matched_id]["email"] = email.strip()

    save_data(data)
    if is_db_connected():
        try:
            db_save_player(matched_id, clean_name, avatar, email)
        except Exception:
            pass
    return data["players"][matched_id]


def create_unique_player(name: str, avatar: str = "🦁", email: str = "") -> Dict[str, Any]:
    """
    Creates a brand new player profile even if the base name already exists,
    assigning a unique identifier and display tag (e.g. 'Prabu #2', 'prabu_2').
    """
    clean_name = name.strip()
    if not clean_name:
        clean_name = "Player"

    data = load_data()
    if "players" not in data:
        data["players"] = {}

    base_id = clean_name.lower().replace(" ", "_")
    new_id = base_id
    new_display = clean_name
    counter = 2

    existing_pids = set(data["players"].keys())
    existing_names = {p.get("name", "").strip().lower() for p in data["players"].values()}

    if new_id in existing_pids or clean_name.lower() in existing_names:
        while f"{base_id}_{counter}" in existing_pids:
            counter += 1
        new_id = f"{base_id}_{counter}"
        new_display = f"{clean_name} #{counter}"

    new_profile = {
        "id": new_id,
        "name": new_display,
        "avatar": avatar,
        "email": email.strip()
    }
    data["players"][new_id] = new_profile
    save_data(data)

    if is_db_connected():
        try:
            db_save_player(new_id, new_display, avatar, email)
        except Exception:
            pass

    return new_profile


def get_all_saved_players() -> List[Dict[str, Any]]:
    """
    Returns all registered player profiles from storage, sorted alphabetically by name.
    """
    data = load_data()
    players = list(data.get("players", {}).values())
    players.sort(key=lambda p: p.get("name", "").lower())
    return players


def set_last_active_player(player_id: str, player_name: str = "") -> None:
    """Remembers the last active player profile across reloads and tab navigations."""
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()
    p_info = data.get("players", {}).get(clean_pid)
    name = player_name or (p_info.get("name") if p_info else clean_pid.title())
    data["last_active_player"] = {"id": clean_pid, "name": name}
    save_data(data)


def get_last_active_player() -> Dict[str, str]:
    """Retrieves the last active player profile, defaulting to Prabu if unassigned."""
    data = load_data()
    last = data.get("last_active_player")
    if last and isinstance(last, dict) and last.get("id"):
        return last
    # Fallback to 'prabu' if exists, otherwise first registered player
    players = get_all_saved_players()
    for p in players:
        if p.get("id") == "prabu":
            return {"id": "prabu", "name": p.get("name", "Prabu")}
    if players:
        return {"id": players[0]["id"], "name": players[0]["name"]}
    return {"id": "prabu", "name": "Prabu"}


def update_settings(smtp_server: str, smtp_port: int, smtp_user: str, smtp_pass: str, enabled: bool) -> None:
    data = load_data()
    data["settings"] = {
        "smtp_server": smtp_server.strip(),
        "smtp_port": int(smtp_port),
        "smtp_user": smtp_user.strip(),
        "smtp_pass": smtp_pass.strip(),
        "email_notifications_enabled": bool(enabled)
    }
    save_data(data)


def record_attempt(player_id: str, date_str: str, score: int, total: int = 5, details: List[Dict[str, Any]] = None, category: str = "pronoun") -> Dict[str, Any]:
    """
    Records an individual attempt for a player on a given date/pack.
    Category distinguishes between 'pronoun' (Possessivartikel) and 'gender' (Artikel: der/die/das).
    Uses case-insensitive player_id.
    """
    data = load_data()
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    record = {
        "player_id": clean_pid,
        "date": date_str,
        "score": score,
        "total": total,
        "timestamp": datetime.now().isoformat(),
        "details": details or [],
        "category": category
    }
    data["attempts"].append(record)
    save_data(data)

    if is_db_connected():
        try:
            db_save_attempt(clean_pid, category, score, total, "", date_str)
        except Exception:
            pass

    return get_player_daily_stats(clean_pid, date_str, data, category=category)


def get_player_daily_stats(player_id: str, date_str: str, data: Dict[str, Any] = None, category: str = "pronoun") -> Dict[str, Any]:
    if data is None:
        data = load_data()
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    player_attempts = [
        a for a in data.get("attempts", [])
        if str(a.get("player_id", "")).strip().lower().replace(" ", "_") == clean_pid
        and a.get("date") == date_str
        and a.get("category", "pronoun") == category
    ]
    if not player_attempts:
        return {
            "attempts_count": 0,
            "total_score": 0,
            "average_score": 0.0,
            "best_score": 0,
            "scores": []
        }
    scores = [a.get("score", 0) for a in player_attempts]
    count = len(scores)
    tot = sum(scores)
    avg = round(tot / count, 2)
    best = max(scores)
    return {
        "attempts_count": count,
        "total_score": tot,
        "average_score": avg,
        "best_score": best,
        "scores": scores
    }


def get_daily_leaderboard(date_str: str, category: str = "pronoun") -> List[Dict[str, Any]]:
    """
    Ranks all players who have played on the given date/pack in the specified category based on:
    1. Average Normalized Score (higher is better)
    2. Best Score (tiebreaker)
    3. Fewest attempts
    """
    data = load_data()
    players = data.get("players", {})
    leaderboard = []

    for pid, pinfo in players.items():
        stats = get_player_daily_stats(pid, date_str, data, category=category)
        if stats["attempts_count"] > 0:
            leaderboard.append({
                "player_id": pid,
                "name": pinfo["name"],
                "avatar": pinfo.get("avatar", "👤"),
                "email": pinfo.get("email", ""),
                "attempts_count": stats["attempts_count"],
                "average_score": stats["average_score"],
                "best_score": stats["best_score"],
                "total_score": stats["total_score"],
                "scores": stats["scores"],
                "has_played": True
            })

    # Sort: highest average_score, then highest best_score, then lowest attempts
    leaderboard.sort(
        key=lambda x: (x["average_score"], x["best_score"], -x["attempts_count"]),
        reverse=True
    )
    return leaderboard


def get_all_time_stats(category: str = "pronoun", include_all_players: bool = True) -> List[Dict[str, Any]]:
    """
    Computes all-time summary for each player for the specified category:
    - Best single score (High Score)
    - Total points earned
    - Overall average
    - Total attempts & days active
    - If include_all_players=True, includes all registered players even if 0 attempts.
    """
    data = load_data()
    players = data.get("players", {})
    attempts = data.get("attempts", [])

    summary = []
    for pid, pinfo in players.items():
        p_attempts = [
            a for a in attempts
            if str(a.get("player_id", "")).strip().lower().replace(" ", "_") == pid.lower()
            and a.get("category", "pronoun") == category
        ]
        count = len(p_attempts)
        if count == 0 and not include_all_players:
            continue
        scores = [a.get("score", 0) for a in p_attempts]
        total_pts = sum(scores)
        overall_avg = round(total_pts / count, 2) if count > 0 else 0.0
        best_score = max(scores) if scores else 0
        unique_days = len(set(a.get("date") for a in p_attempts))

        summary.append({
            "player_id": pid,
            "name": pinfo["name"],
            "avatar": pinfo.get("avatar", "👤"),
            "total_attempts": count,
            "total_points": total_pts,
            "best_score": best_score,
            "overall_average": overall_avg,
            "days_active": unique_days
        })
    summary.sort(key=lambda x: (x["best_score"], x["overall_average"], x["total_points"]), reverse=True)
    return summary


def get_player_continuous_history(player_id: str, category: str = "pronoun") -> Dict[str, Any]:
    """
    Computes a player's continuous daily journey across all their sessions:
    - Automatically segments attempts into chronological distinct days (Day 1, Day 2, Day 3...)
    - Tracks whether today has already been played
    - Computes current day number for the player
    - Calculates daily averages, score logs, and improvement trends
    """
    from collections import OrderedDict
    from datetime import date

    data = load_data()
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    p_attempts = [
        a for a in data.get("attempts", [])
        if str(a.get("player_id", "")).strip().lower().replace(" ", "_") == clean_pid
        and a.get("category", "pronoun") == category
    ]

    p_attempts.sort(key=lambda a: a.get("timestamp", ""))

    days_map = OrderedDict()
    for a in p_attempts:
        d = a.get("date", "")
        cal_date = a.get("timestamp", "")[:10] or d
        key = cal_date if cal_date and not d.startswith("pack-") else d
        if not key:
            key = "day-1"
        if key not in days_map:
            days_map[key] = []
        days_map[key].append(a)

    today_iso = date.today().isoformat()
    history = []
    prev_avg = None

    for idx, (day_key, att_list) in enumerate(days_map.items(), start=1):
        scores = [a.get("score", 0) for a in att_list]
        avg = round(sum(scores) / len(scores), 2)
        best = max(scores)
        pct = round((avg / 5.0) * 100, 1)

        if prev_avg is None:
            trend = "🚀 Initial Baseline"
            trend_delta = 0.0
        else:
            diff = round(avg - prev_avg, 2)
            trend_delta = diff
            if diff > 0:
                trend = f"📈 +{diff:.2f} (+{round(diff/5.0*100, 1)}%) Improving!"
            elif diff < 0:
                trend = f"📉 {diff:.2f} Needs Review"
            else:
                trend = "🎯 Steady Performance"
        prev_avg = avg

        is_today = (day_key == today_iso)
        history.append({
            "day_number": idx,
            "date": day_key,
            "label": f"Day {idx} ({day_key})",
            "attempts_count": len(scores),
            "scores": scores,
            "average_score": avg,
            "best_score": best,
            "pct": pct,
            "trend": trend,
            "trend_delta": trend_delta,
            "is_today": is_today
        })

    is_played_today = any(h["is_today"] for h in history)
    if is_played_today:
        today_record = next(h for h in history if h["is_today"])
        current_day_number = today_record["day_number"]
        today_stats = today_record
    else:
        current_day_number = len(history) + 1
        today_stats = None

    all_scores = [a.get("score", 0) for a in p_attempts]
    overall_avg = round(sum(all_scores) / len(all_scores), 2) if all_scores else 0.0
    overall_pct = round((overall_avg / 5.0) * 100, 1) if all_scores else 0.0

    if len(history) >= 2:
        first_avg = history[0]["average_score"]
        last_avg = history[-1]["average_score"]
        total_diff = round(last_avg - first_avg, 2)
        if total_diff > 0:
            improvement_summary = f"📈 Excellent! Overall score improved by +{total_diff:.2f} marks (+{round(total_diff/5.0*100, 1)}%) since Day 1!"
        elif total_diff == 0:
            improvement_summary = f"🎯 Solid consistency! Maintaining {overall_avg:.2f}/5.0 average across {len(history)} days."
        else:
            improvement_summary = f"💪 Practicing consistently. Keep retaking to boost your score to the next tier!"
    elif len(history) == 1:
        improvement_summary = f"🌟 Great start! Completed Day 1 with an average of {history[0]['average_score']:.2f}/5.0. Come back tomorrow for Day 2!"
    else:
        improvement_summary = "👋 Welcome! Start Day 1 today to begin your continuous Goethe B1 journey!"

    return {
        "player_id": clean_pid,
        "history": history,
        "current_day_number": current_day_number,
        "is_played_today": is_played_today,
        "today_stats": today_stats,
        "total_days_completed": len(history),
        "total_attempts": len(p_attempts),
        "overall_average": overall_avg,
        "overall_pct": overall_pct,
        "improvement_summary": improvement_summary
    }


def get_shared_creator_key() -> str:
    """Returns stored Gemini API key from Streamlit secrets, environment, or settings."""
    try:
        import streamlit as st
        if hasattr(st, "secrets") and "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    env_key = os.environ.get("GEMINI_API_KEY", "")
    if env_key:
        return env_key
    data = load_data()
    return data.get("settings", {}).get("gemini_api_key", "")


def get_gemini_api_key() -> str:
    """
    Returns active Gemini API key based on visitor selection:
    1. Visitor's custom user-supplied key in session state (unlimited).
    2. Master account: unlimited Shared Creator Key (no daily IP cap).
    3. Shared creator key IF the user opted into Shared/Demo Mode AND their IP
       still has time remaining in its 15-minute daily allowance.
    4. Empty string if not configured yet or daily IP allowance is exhausted.
    """
    try:
        import streamlit as st
        custom = st.session_state.get("user_gemini_api_key", "").strip()
        if custom:
            return custom
        auth_u = st.session_state.get("authenticated_user") or {}
        if str(auth_u.get("role", "user")).lower() == "master" or bool(auth_u.get("is_master", False)):
            return get_shared_creator_key()
        if st.session_state.get("use_shared_creator_key", False):
            if st.session_state.get("creator_ip_limit_exceeded", False):
                return ""
            return get_shared_creator_key()
    except Exception:
        pass
    return ""


def is_using_shared_key() -> bool:
    """Checks if current session is using the shared creator fallback key."""
    try:
        import streamlit as st
        custom = st.session_state.get("user_gemini_api_key", "").strip()
        return not bool(custom) and bool(st.session_state.get("use_shared_creator_key", False))
    except Exception:
        return False


def save_gemini_api_key(key: str) -> None:
    """Saves Gemini API key to persistent settings."""
    data = load_data()
    if "settings" not in data:
        data["settings"] = DEFAULT_SETTINGS.copy()
    data["settings"]["gemini_api_key"] = key.strip()
    save_data(data)


def get_lsrw_data(player_id: str) -> Dict[str, Any]:
    """Retrieves saved LSRW conversation state and topic tracking for a player."""
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()
    lsrw_store = data.get("lsrw_store", {})
    return lsrw_store.get(clean_pid, {
        "practiced_list": [],
        "explained_list": [],
        "has_seen_kasus": False,
        "chat_history": []
    })


def save_lsrw_data(player_id: str, state: Dict[str, Any]) -> None:
    """Persists LSRW conversation state and topic tracking for a player."""
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()
    if "lsrw_store" not in data:
        data["lsrw_store"] = {}
    data["lsrw_store"][clean_pid] = state
    save_data(data)


# ==============================================================================
# CUMULATIVE LSRW TOPIC TRACKING
# ==============================================================================

def get_learned_topics(player_id: str) -> List[Dict[str, str]]:
    """
    Returns cumulative list of learned grammar topics for a player.
    Each entry: {"topic": "Preposition", "date": "2026-11-15"}
    Topics accumulate over time. Incorporates current_topic, practiced_list,
    and explained_list from chat or manual additions.
    """
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()
    lsrw_store = data.get("lsrw_store", {})
    player_data = lsrw_store.get(clean_pid, {})
    learned = list(player_data.get("learned_topics", []))
    existing_lower = [t["topic"].strip().lower() for t in learned]

    # Incorporate current_topic, practiced_list, explained_list if not already present
    curr = player_data.get("current_topic")
    if curr and curr.strip().lower() not in existing_lower:
        learned.append({"topic": curr.strip(), "date": date.today().isoformat()})
        existing_lower.append(curr.strip().lower())

    for item in player_data.get("practiced_list", []):
        if item.strip().lower() not in existing_lower:
            learned.append({"topic": item.strip(), "date": date.today().isoformat()})
            existing_lower.append(item.strip().lower())

    for item in player_data.get("explained_list", []):
        if item.strip().lower() not in existing_lower:
            learned.append({"topic": item.strip(), "date": date.today().isoformat()})
            existing_lower.append(item.strip().lower())

    # Fallback to last active player or primary player topics if current ID has none
    if not learned:
        last_p = get_last_active_player()
        last_id = last_p.get("id", "prabu") if last_p else "prabu"
        if last_id != clean_pid:
            p_topics = lsrw_store.get(last_id, {}).get("learned_topics", [])
            for pt in p_topics:
                if pt.get("topic", "").strip().lower() not in existing_lower:
                    learned.append(pt)
                    existing_lower.append(pt.get("topic", "").strip().lower())

    # Safe Baseline Fallback: Ensure learner is never blocked on blank state
    if not learned:
        learned = [
            {"topic": "Präpositionen (Wechselpräpositionen)", "date": date.today().isoformat()}
        ]

    return learned


def add_learned_topic(player_id: str, topic: str) -> None:
    """Adds a grammar topic to the player's cumulative learned list (no duplicates)."""
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    clean_topic = topic.strip()
    if not clean_topic:
        return

    data = load_data()
    lsrw_store = data.setdefault("lsrw_store", {})

    # Determine targets: the requested pid plus the primary active player if pid is generic guest/gast
    targets = [clean_pid]
    if clean_pid in ("guest", "gast", ""):
        last_p = get_last_active_player()
        target_id = last_p.get("id", "prabu") if last_p else "prabu"
        if target_id not in targets:
            targets.append(target_id)

    for t_pid in targets:
        player_data = lsrw_store.setdefault(t_pid, {})
        learned = player_data.setdefault("learned_topics", [])
        existing_lower = [t["topic"].lower() for t in learned]
        if clean_topic.lower() not in existing_lower:
            learned.append({"topic": clean_topic, "date": date.today().isoformat()})

    save_data(data)

    if is_db_connected():
        for t_pid in targets:
            try:
                db_add_learned_topic(t_pid, clean_topic)
            except Exception:
                pass


def remove_learned_topic(player_id: str, topic: str) -> None:
    """Removes a grammar topic from the player's learned list."""
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()
    lsrw_store = data.get("lsrw_store", {})
    player_data = lsrw_store.get(clean_pid, {})
    learned = player_data.get("learned_topics", [])
    topic_clean = topic.strip().lower()
    player_data["learned_topics"] = [t for t in learned if t["topic"].strip().lower() != topic_clean]
    if player_data.get("current_topic") and str(player_data.get("current_topic")).strip().lower() == topic_clean:
        player_data["current_topic"] = None
    if "practiced_list" in player_data:
        player_data["practiced_list"] = [t for t in player_data["practiced_list"] if t.strip().lower() != topic_clean]
    if "explained_list" in player_data:
        player_data["explained_list"] = [t for t in player_data["explained_list"] if t.strip().lower() != topic_clean]
    save_data(data)


def clear_learned_topics(player_id: str) -> None:
    """Removes ALL grammar topics and exam history for the player to start completely fresh."""
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()
    lsrw_store = data.setdefault("lsrw_store", {})
    if clean_pid in lsrw_store:
        lsrw_store[clean_pid]["learned_topics"] = []
        lsrw_store[clean_pid]["current_topic"] = None
        lsrw_store[clean_pid]["practiced_list"] = []
        lsrw_store[clean_pid]["explained_list"] = []
        lsrw_store[clean_pid]["module_scores"] = []
    save_data(data)


def save_lsrw_module_score(player_id: str, module: str, score: int, total: int, topics_tested: List[str]) -> None:
    """
    Saves a score for a specific LSRW module attempt.
    Module: 'reading', 'writing', 'listening', 'speaking'
    """
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()
    lsrw_store = data.setdefault("lsrw_store", {})
    player_data = lsrw_store.setdefault(clean_pid, {})
    scores = player_data.setdefault("module_scores", [])
    scores.append({
        "module": module,
        "score": score,
        "total": total,
        "topics": topics_tested,
        "date": date.today().isoformat(),
        "timestamp": datetime.now().isoformat()
    })
    save_data(data)

    if is_db_connected():
        try:
            db_save_attempt(clean_pid, f"lsrw_{module}", score, total, ", ".join(topics_tested), date.today().isoformat())
        except Exception:
            pass


def get_lsrw_module_history(player_id: str, module: str = None) -> List[Dict[str, Any]]:
    """
    Returns score history for LSRW modules. If module is None, returns all.
    """
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()
    lsrw_store = data.get("lsrw_store", {})
    player_data = lsrw_store.get(clean_pid, {})
    scores = player_data.get("module_scores", [])
    if module:
        return [s for s in scores if s.get("module") == module]
    return scores


def save_lsrw_submission(
    player_id: str,
    module: str,
    topic: str,
    prompt_data: Dict[str, Any],
    user_submission: str,
    feedback: str,
    score: int,
    total: int
) -> None:
    """
    Saves a complete LSRW submission record, auto-registers the topic as learned,
    and updates both local JSON and Neon Postgres.
    """
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    clean_topic = topic.strip() if topic else "B1 Grammatik"
    data = load_data()
    lsrw_store = data.setdefault("lsrw_store", {})
    player_data = lsrw_store.setdefault(clean_pid, {})
    submissions = player_data.setdefault("submissions", [])
    entry = {
        "module": module,
        "topic": clean_topic,
        "prompt_data": prompt_data or {},
        "user_submission": user_submission or "",
        "feedback": feedback or "",
        "score": score,
        "total": total,
        "date": date.today().isoformat(),
        "timestamp": datetime.now().isoformat()
    }
    submissions.append(entry)
    save_data(data)

    # 1. Also update score history
    save_lsrw_module_score(player_id, module, score, total, [clean_topic])

    # 2. Automatically register this topic as learned so future exercises build on it cumulatively!
    if clean_topic:
        add_learned_topic(player_id, clean_topic)

    # 3. Save to Neon Postgres for persistent cloud durability
    if is_db_connected():
        try:
            db_save_lsrw_submission(
                clean_pid,
                module,
                clean_topic,
                prompt_data or {},
                user_submission or "",
                feedback or "",
                score,
                total
            )
        except Exception:
            pass


def get_lsrw_submissions(player_id: str, module: str = None, limit: int = 30) -> List[Dict[str, Any]]:
    """
    Retrieves full submission history and AI corrections (Postgres with local JSON fallback).
    """
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    if is_db_connected():
        try:
            db_subs = db_get_lsrw_submissions(clean_pid, module=module, limit=limit)
            if db_subs:
                return db_subs
        except Exception:
            pass

    data = load_data()
    lsrw_store = data.get("lsrw_store", {})
    player_data = lsrw_store.get(clean_pid, {})
    subs = player_data.get("submissions", [])
    if module:
        subs = [s for s in subs if s.get("module") == module]
    return list(reversed(subs[-limit:]))


def clear_lsrw_submissions(player_id: str) -> None:
    """Removes all saved LSRW submissions and module score history for a player."""
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()
    lsrw_store = data.setdefault("lsrw_store", {})
    if clean_pid in lsrw_store:
        lsrw_store[clean_pid]["submissions"] = []
        lsrw_store[clean_pid]["module_scores"] = []
    save_data(data)
    if is_db_connected():
        try:
            db_clear_lsrw_submissions(clean_pid)
        except Exception:
            pass



# ==============================================================================
# 10-DAY MILESTONE & TOPIC REPOSITORY (CONTINUOUS DUEL TOPIC EXPANSION)
# ==============================================================================

PRESET_B1_TOPICS = [
    "Weak Masculine Declination (N-Deklination)",
    "Passiv (Präsens & Präteritum)",
    "Relativsätze (Nominativ, Akkusativ, Dativ)",
    "Konjunktiv II (Wünsche & Ratschläge)",
    "Nebensätze mit weil, obwohl, da, dass",
    "Adjektivdeklination (Typ 1, 2, 3)",
    "Verben mit festen Präpositionen",
    "Infinitivkonstruktionen (um...zu / ohne...zu)",
    "Reflexive Verben im Akkusativ & Dativ"
]


def get_community_topics(category: str = "pronoun") -> List[str]:
    """
    Returns all topics unlocked across the entire learner community.
    Includes presets plus any custom topic created by any player.
    """
    topics_set = set(PRESET_B1_TOPICS)

    # 1. Fetch from Neon DB if connected
    if is_db_connected():
        try:
            db_topics = db_get_all_community_topics(category=category)
            for t in db_topics:
                if t and t.strip():
                    topics_set.add(t.strip())
        except Exception:
            pass

    # 2. Fetch from local JSON storage
    data = load_data()
    saved_com = data.get("community_topics", {}).get(category, [])
    for t in saved_com:
        if t and t.strip():
            topics_set.add(t.strip())

    # Include topics from any player's unlocked topics
    for p_obj in data.get("players", {}).values():
        for t in p_obj.get("unlocked_topics", {}).get(category, []):
            if t and t.strip():
                topics_set.add(t.strip())

    return sorted(list(topics_set))


def get_player_unlocked_topics(player_id: str, category: str = "pronoun") -> List[str]:
    """
    Returns the list of topics unlocked by a player.
    Always includes the baseline topic first:
    - Translation Duel: 'Possessivartikel (Baseline)'
    - Der/Die/Das Duel: 'Goethe B1 Nouns (Baseline)'
    """
    baseline = "Possessivartikel (Baseline)" if category == "pronoun" else "Goethe B1 Nouns (Baseline)"
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()

    player_obj = data.get("players", {}).get(clean_pid, {})
    unlocked = player_obj.get("unlocked_topics", {}).get(category, [])

    result = [baseline]
    for t in unlocked:
        if t != baseline and t not in result:
            result.append(t)
    return result


def add_player_unlocked_topic(player_id: str, topic: str, category: str = "pronoun") -> bool:
    """
    Unlocks a new grammar topic for a player and sets it as active.
    Also registers the topic into community topics so other learners see it.
    """
    clean_topic = topic.strip()
    if not clean_topic:
        return False
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()

    if "players" not in data:
        data["players"] = {}
    player_obj = data["players"].setdefault(clean_pid, {"id": clean_pid, "name": clean_pid})

    unlocked_map = player_obj.setdefault("unlocked_topics", {})
    topic_list = unlocked_map.setdefault(category, [])
    if clean_topic not in topic_list:
        topic_list.append(clean_topic)

    # Set as active topic
    player_obj.setdefault("current_topic", {})[category] = clean_topic

    # Save to community topics
    com_map = data.setdefault("community_topics", {})
    com_list = com_map.setdefault(category, [])
    if clean_topic not in com_list:
        com_list.append(clean_topic)

    save_data(data)

    if is_db_connected():
        try:
            db_add_learned_topic(clean_pid, clean_topic)
        except Exception:
            pass

    return True


def get_player_current_topic(player_id: str, category: str = "pronoun") -> str:
    """Returns the player's currently selected topic."""
    baseline = "Possessivartikel (Baseline)" if category == "pronoun" else "Goethe B1 Nouns (Baseline)"
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()
    player_obj = data.get("players", {}).get(clean_pid, {})
    cur = player_obj.get("current_topic", {}).get(category)
    return cur if cur else baseline


def set_player_current_topic(player_id: str, topic: str, category: str = "pronoun") -> bool:
    """Sets the player's active duel topic."""
    clean_topic = topic.strip()
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    data = load_data()
    if "players" not in data:
        data["players"] = {}
    player_obj = data["players"].setdefault(clean_pid, {"id": clean_pid, "name": clean_pid})
    player_obj.setdefault("current_topic", {})[category] = clean_topic
    save_data(data)
    return True


def get_repo_questions_for_topic(topic: str, category: str = "pronoun") -> List[Dict[str, Any]]:
    """
    Fetches stored questions for a given topic from DB (questions_repo) or local storage.
    """
    clean_topic = topic.strip()

    # Pre-defined Gender Chapters priority
    if category == "gender":
        try:
            from src.gender_questions import get_predefined_gender_questions
            pre_qs = get_predefined_gender_questions(clean_topic)
            if pre_qs:
                return pre_qs
        except Exception:
            pass

    # 1. Check Neon DB first
    if is_db_connected():
        try:
            db_qs = db_get_repo_questions(clean_topic, category=category)
            if db_qs:
                return db_qs
        except Exception:
            pass

    # 2. Check local JSON fallback
    data = load_data()
    repo = data.get("questions_repo", {}).get(category, {})
    return repo.get(clean_topic, [])


def save_repo_questions_for_topic(topic: str, category: str, questions_list: List[Dict[str, Any]], created_by: str = "ai") -> int:
    """
    Saves a batch of questions for a topic into both Neon DB (questions_repo) and local storage.
    """
    clean_topic = topic.strip()
    if not clean_topic or not questions_list:
        return 0

    # Ensure each question has unique id & topic attribute
    for idx, q in enumerate(questions_list, start=1001):
        if "id" not in q:
            q["id"] = int(f"{abs(hash(clean_topic)) % 10000}{idx}")
        if "topic" not in q:
            q["topic"] = clean_topic
        if "category" not in q:
            q["category"] = category

    # 1. Save to Neon DB
    db_saved = 0
    if is_db_connected():
        try:
            db_saved = db_save_repo_questions(clean_topic, category, questions_list, created_by=created_by)
        except Exception:
            pass

    # 2. Save to local JSON
    data = load_data()
    repo = data.setdefault("questions_repo", {}).setdefault(category, {})
    existing = repo.setdefault(clean_topic, [])
    # Append without duplicating by target_de
    existing_targets = {q.get("target_de", "").strip().lower() for q in existing}
    added = 0
    for q in questions_list:
        t_de = q.get("target_de", "").strip().lower()
        if t_de and t_de not in existing_targets:
            existing.append(q)
            existing_targets.add(t_de)
            added += 1
    save_data(data)
    return db_saved or added

