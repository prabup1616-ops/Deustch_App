"""
Authentication & Per-IP Daily Usage Service.
- Password hashing uses salted PBKDF2-HMAC-SHA256 (260,000 iterations) with
  timing-safe verification via hmac.compare_digest.
- Stores accounts in PostgreSQL `user_accounts` (with local JSON fallback when offline).
- Enforces a 15-minute daily allowance per client IP when using the Shared Creator Key.
"""

from datetime import date
import hashlib
import hmac
import re
import secrets
import time
from typing import Any, Dict, Optional, Tuple

import storage
from src.db import (
    db_clear_exercise_bank,
    db_create_user_account,
    db_delete_player_scores,
    db_delete_user_account,
    db_get_ip_usage,
    db_get_student_batches,
    db_get_user_account,
    db_join_batch,
    db_list_ip_usage,
    db_list_user_accounts,
    db_reset_ip_usage,
    db_update_ip_usage,
    db_update_user_password,
    db_update_user_role,
    init_db,
    is_db_connected,
)

PBKDF2_ITERATIONS = 260_000
DAILY_CREATOR_KEY_LIMIT_SECONDS = 30 * 60  # 30 minutes per IP per day (demo cap)
MAX_TICK_DELTA_SECONDS = 60  # Cap single rerun delta so idle tabs don't drain quota


def _ensure_tables_once() -> None:
    """Ensures auth & IP-quota tables exist in PostgreSQL (run once per process)."""
    global _TABLES_READY
    if _TABLES_READY:
        return
    if is_db_connected():
        try:
            init_db()
            _TABLES_READY = True
        except Exception:
            pass


_TABLES_READY = False


def is_master_user(user: Optional[Dict[str, Any]] = None) -> bool:
    """Returns True when the given or currently signed-in user has master privileges."""
    if user is None:
        try:
            import streamlit as st
            user = st.session_state.get("authenticated_user")
        except Exception:
            return False
    if not isinstance(user, dict):
        return False
    return str(user.get("role", "user")).lower() == "master" or bool(user.get("is_master", False))


def is_tutor_user(user: Optional[Dict[str, Any]] = None) -> bool:
    """Returns True when the given or currently signed-in user has tutor (or master) privileges."""
    if user is None:
        try:
            import streamlit as st
            user = st.session_state.get("authenticated_user")
        except Exception:
            return False
    if not isinstance(user, dict):
        return False
    return str(user.get("role", "user")).lower() in ("tutor", "master") or bool(user.get("is_master", False))


def hash_password(password: str) -> str:
    """Hashes a plaintext password using salted PBKDF2-HMAC-SHA256."""
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifies a plaintext password against a stored PBKDF2-SHA256 hash (timing-safe)."""
    if not password or not stored_hash:
        return False
    parts = str(stored_hash).split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected_hex = parts[3]
        computed = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            iterations,
        ).hex()
        return hmac.compare_digest(computed, expected_hex)
    except Exception:
        return False


def _normalize_username(raw_username: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_]", "_", str(raw_username).strip().lower())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned


def _get_local_account(identifier: str) -> Optional[Dict[str, Any]]:
    data = storage.load_data()
    accounts = data.get("user_accounts", {})
    clean = str(identifier).strip().lower()
    for pid, acc in accounts.items():
        if (
            pid.lower() == clean
            or str(acc.get("username", "")).lower() == clean
            or (acc.get("email") and str(acc.get("email", "")).lower() == clean)
        ):
            return dict(acc)
    return None


def _save_local_account(acc: Dict[str, Any]) -> None:
    data = storage.load_data()
    accounts = data.setdefault("user_accounts", {})
    accounts[acc["player_id"]] = acc
    storage.save_data(data)


def register_user(
    username: str,
    password: str,
    confirm_password: str,
    email: str = "",
    avatar: str = "🦁",
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """Validates input, hashes password, and creates a new SQL user account."""
    _ensure_tables_once()

    display_name = str(username or "").strip()
    if len(display_name) < 3:
        return False, "Username must be at least 3 characters long.", None
    if len(display_name) > 40:
        return False, "Username must be 40 characters or fewer.", None

    player_id = _normalize_username(display_name)
    if len(player_id) < 3:
        return False, "Please use at least 3 letters or numbers in your username.", None

    clean_email = str(email or "").strip().lower()
    if clean_email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", clean_email):
        return False, "Please enter a valid email address (or leave it blank).", None

    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters long.", None
    if password != confirm_password:
        return False, "Passwords do not match.", None

    # Check if account already exists in SQL or local store
    if is_db_connected():
        existing = db_get_user_account(player_id) or (db_get_user_account(clean_email) if clean_email else None)
        if existing:
            return False, "That username or email is already registered. Please sign in instead.", None
    else:
        existing = _get_local_account(player_id) or (_get_local_account(clean_email) if clean_email else None)
        if existing:
            return False, "That username or email is already registered. Please sign in instead.", None

    pw_hash = hash_password(password)
    account_record = {
        "player_id": player_id,
        "username": player_id,
        "display_name": display_name,
        "email": clean_email,
        "avatar": avatar or "🦁",
        "password_hash": pw_hash,
    }

    if is_db_connected():
        saved = db_create_user_account(
            player_id=player_id,
            username=player_id,
            display_name=display_name,
            email=clean_email,
            avatar=avatar or "🦁",
            password_hash=pw_hash,
        )
        if not saved:
            return False, "Could not create your account right now. Please try again.", None

    # Keep local fallback & player registry in sync (without leaking plaintext password)
    _save_local_account(account_record)
    storage.get_or_create_player(display_name, avatar or "🦁", clean_email)

    public_user = {
        "player_id": player_id,
        "username": player_id,
        "name": display_name,
        "email": clean_email,
        "avatar": avatar or "🦁",
        "role": "user",
        "is_master": False,
    }
    return True, "Account created successfully!", public_user


def authenticate_user(identifier: str, password: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """Verifies username/email + password against the stored salted hash."""
    _ensure_tables_once()

    clean_id = str(identifier or "").strip()
    if not clean_id or not password:
        return False, "Please enter both your username (or email) and password.", None

    norm_id = _normalize_username(clean_id) if "@" not in clean_id else clean_id.lower()
    account = None
    if is_db_connected():
        account = db_get_user_account(clean_id) or db_get_user_account(norm_id)
    if not account:
        account = _get_local_account(clean_id) or _get_local_account(norm_id)

    if not account or not verify_password(password, account.get("password_hash", "")):
        return False, "Incorrect username/email or password.", None

    role = str(account.get("role") or "user").lower()
    joined_batches = []
    if is_db_connected():
        try:
            joined_batches = [b["batch_code"] for b in db_get_student_batches(account["player_id"])]
        except Exception:
            joined_batches = []
    public_user = {
        "player_id": account["player_id"],
        "username": account.get("username", account["player_id"]),
        "name": account.get("display_name") or account.get("username") or account["player_id"].title(),
        "email": account.get("email", ""),
        "avatar": account.get("avatar", "🦁"),
        "role": role,
        "is_master": role == "master",
        "is_tutor": role in ("tutor", "master"),
        "batch_codes": joined_batches,
    }
    return True, "Welcome back!", public_user


# ==============================================================================
# PER-IP DAILY USAGE QUOTA (15 MINUTES / DAY FOR SHARED CREATOR KEY)
# ==============================================================================

def get_client_ip() -> str:
    """Safely extracts the client IP from Streamlit request headers."""
    try:
        import streamlit as st
        headers = getattr(getattr(st, "context", None), "headers", None)
        if headers:
            for hdr in ("Cf-Connecting-Ip", "X-Real-Ip", "X-Forwarded-For", "cf-connecting-ip", "x-real-ip", "x-forwarded-for"):
                val = headers.get(hdr)
                if val:
                    ip = str(val).split(",")[0].strip()
                    if ip:
                        return ip[:64]
    except Exception:
        pass
    return "127.0.0.1"


def get_ip_daily_status(ip_address: Optional[str] = None) -> Dict[str, Any]:
    """Reads remaining daily Shared Creator Key allowance without incrementing."""
    _ensure_tables_once()
    if ip_address is None and is_master_user():
        return {
            "ip": "master",
            "seconds_used": 0,
            "seconds_remaining": 999999,
            "limit_exceeded": False,
            "unlimited": True,
        }
    ip = (ip_address or get_client_ip()).strip()[:64]
    today = date.today().isoformat()
    if is_db_connected():
        used = db_get_ip_usage(ip, today).get("seconds_used", 0)
    else:
        data = storage.load_data()
        used = int(data.get("ip_usage_daily", {}).get(f"{ip}|{today}", 0))
    remaining = max(0, DAILY_CREATOR_KEY_LIMIT_SECONDS - used)
    return {
        "ip": ip,
        "seconds_used": used,
        "seconds_remaining": remaining,
        "limit_exceeded": remaining <= 0,
        "unlimited": False,
    }


def tick_ip_creator_key_usage(
    ip_address: Optional[str] = None,
    session_last_ts: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Records elapsed active seconds (capped at 60s per rerun) against the client IP's
    daily 15-minute Shared Creator Key quota in SQL (or local JSON fallback).
    Master users bypass the limit entirely.
    """
    _ensure_tables_once()
    now = time.time()
    if ip_address is None and is_master_user():
        return {
            "ip": "master",
            "seconds_used": 0,
            "seconds_remaining": 999999,
            "limit_exceeded": False,
            "unlimited": True,
            "now_ts": now,
        }
    ip = (ip_address or get_client_ip()).strip()[:64]
    today = date.today().isoformat()

    add_sec = 0
    if session_last_ts and session_last_ts > 0:
        delta = now - float(session_last_ts)
        if delta >= 1.0:
            add_sec = int(min(delta, MAX_TICK_DELTA_SECONDS))

    if is_db_connected():
        if add_sec > 0:
            used = db_update_ip_usage(ip, today, add_sec, now)
        else:
            used = db_get_ip_usage(ip, today).get("seconds_used", 0)
    else:
        data = storage.load_data()
        usage_map = data.setdefault("ip_usage_daily", {})
        key = f"{ip}|{today}"
        used = int(usage_map.get(key, 0)) + add_sec
        if add_sec > 0:
            usage_map[key] = used
            storage.save_data(data)

    remaining = max(0, DAILY_CREATOR_KEY_LIMIT_SECONDS - used)
    return {
        "ip": ip,
        "seconds_used": used,
        "seconds_remaining": remaining,
        "limit_exceeded": remaining <= 0,
        "unlimited": False,
        "now_ts": now,
    }


def format_seconds_mmss(seconds: int) -> str:
    sec = max(0, int(seconds))
    m, s = divmod(sec, 60)
    return f"{m:02d}:{s:02d}"


# ==============================================================================
# MASTER ADMIN CONTROLS (SQL + LOCAL FALLBACK)
# ==============================================================================

def list_all_accounts() -> list:
    _ensure_tables_once()
    if is_db_connected():
        return db_list_user_accounts()
    data = storage.load_data()
    out = []
    for pid, acc in data.get("user_accounts", {}).items():
        out.append({
            "player_id": pid,
            "username": acc.get("username", pid),
            "display_name": acc.get("display_name", pid),
            "email": acc.get("email", ""),
            "avatar": acc.get("avatar", "🦁"),
            "role": acc.get("role", "user"),
            "created_at": acc.get("created_at", ""),
        })
    return out


def set_user_role(player_id: str, role: str) -> Tuple[bool, str]:
    _ensure_tables_once()
    raw_role = str(role).lower().strip()
    clean_role = raw_role if raw_role in ("user", "tutor", "master") else "user"
    if is_db_connected():
        ok = db_update_user_role(player_id, clean_role)
        return (ok, f"Updated role to '{clean_role}'." if ok else "Failed to update role.")
    data = storage.load_data()
    if player_id in data.get("user_accounts", {}):
        data["user_accounts"][player_id]["role"] = clean_role
        storage.save_data(data)
        return True, f"Updated role to '{clean_role}'."
    return False, "Account not found."


def reset_user_password(player_id: str, new_password: str) -> Tuple[bool, str]:
    _ensure_tables_once()
    if not new_password or len(new_password) < 6:
        return False, "Password must be at least 6 characters long."
    pw_hash = hash_password(new_password)
    ok = True
    if is_db_connected():
        ok = db_update_user_password(player_id, pw_hash)
    data = storage.load_data()
    if player_id in data.get("user_accounts", {}):
        data["user_accounts"][player_id]["password_hash"] = pw_hash
        storage.save_data(data)
    return (ok, "Password updated successfully." if ok else "Failed to update password.")


def delete_user_account(player_id: str) -> Tuple[bool, str]:
    _ensure_tables_once()
    if is_db_connected():
        ok = db_delete_user_account(player_id)
        if not ok:
            return False, "Could not delete account."
    data = storage.load_data()
    acc = data.get("user_accounts", {}).get(player_id)
    if acc and str(acc.get("role", "user")).lower() == "master":
        return False, "Cannot delete a master account."
    data.get("user_accounts", {}).pop(player_id, None)
    storage.save_data(data)
    return True, f"Deleted account '{player_id}'."


def list_today_ip_usage() -> list:
    _ensure_tables_once()
    today = date.today().isoformat()
    if is_db_connected():
        return db_list_ip_usage(today)
    data = storage.load_data()
    rows = []
    suffix = f"|{today}"
    for k, v in data.get("ip_usage_daily", {}).items():
        if k.endswith(suffix):
            rows.append({
                "ip_address": k[:-len(suffix)],
                "usage_date": today,
                "seconds_used": int(v),
            })
    rows.sort(key=lambda r: r["seconds_used"], reverse=True)
    return rows


def reset_ip_quota(ip_address: Optional[str] = None) -> Tuple[bool, str]:
    _ensure_tables_once()
    today = date.today().isoformat()
    ok = True
    if is_db_connected():
        ok = db_reset_ip_usage(today, ip_address)
    data = storage.load_data()
    usage_map = data.get("ip_usage_daily", {})
    if ip_address:
        usage_map.pop(f"{ip_address}|{today}", None)
    else:
        for k in list(usage_map.keys()):
            if k.endswith(f"|{today}"):
                usage_map.pop(k, None)
    storage.save_data(data)
    msg = f"Reset daily limit for {ip_address}." if ip_address else "Reset today's limits for all IPs."
    return (ok, msg if ok else "Failed to reset IP limit.")


def reset_player_scores(player_id: str) -> Tuple[bool, str]:
    _ensure_tables_once()
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    ok = True
    if is_db_connected():
        ok = db_delete_player_scores(clean_pid)
    data = storage.load_data()
    data["attempts"] = [
        a for a in data.get("attempts", [])
        if str(a.get("player_id", "")).strip().lower().replace(" ", "_") != clean_pid
    ]
    storage.save_data(data)
    return (ok, f"Cleared duel scores for '{clean_pid}'." if ok else "Failed to clear scores.")


def clear_cached_exercises() -> Tuple[bool, str]:
    _ensure_tables_once()
    ok = True
    if is_db_connected():
        ok = db_clear_exercise_bank()
    return (ok, "Cleared cached LSRW exercise bank." if ok else "Failed to clear exercise bank.")
