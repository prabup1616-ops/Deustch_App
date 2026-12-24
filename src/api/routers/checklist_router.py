"""
FastAPI Router for the per-user B1 Topics Checklist.
Allows React/PWA frontends to load and update checklist progress asynchronously
against Neon PostgreSQL (with local JSON fallback when offline).
"""

import json
import os
from typing import Dict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import storage
from src.config import BASE_DIR
from src.db import db_get_topic_checklist, db_set_topic_checklist_status, is_db_connected

router = APIRouter(prefix="/api/checklist", tags=["B1 Topics Checklist"])
SYLLABUS_FILE = os.path.join(BASE_DIR, "data", "b1_syllabus.json")


class ChecklistUpdateRequest(BaseModel):
    topic_id: str
    status: str  # "todo" | "preparing" | "done"


class ChecklistBulkUpdateRequest(BaseModel):
    updates: Dict[str, str]


@router.get("/syllabus")
async def get_syllabus():
    if not os.path.exists(SYLLABUS_FILE):
        raise HTTPException(status_code=404, detail="Syllabus file not found.")
    with open(SYLLABUS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


@router.get("/{player_id}")
async def get_user_checklist(player_id: str):
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    if is_db_connected():
        status_map = db_get_topic_checklist(clean_pid)
    else:
        data = storage.load_data()
        status_map = dict(data.get("topic_checklist", {}).get(clean_pid, {}))
    return {"player_id": clean_pid, "status_map": status_map}


@router.post("/{player_id}")
async def update_user_checklist(player_id: str, payload: ChecklistUpdateRequest):
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    clean_status = payload.status if payload.status in ("todo", "preparing", "done") else "todo"
    if is_db_connected():
        ok = db_set_topic_checklist_status(clean_pid, payload.topic_id, clean_status)
        if not ok:
            raise HTTPException(status_code=500, detail="Database update failed.")
    else:
        data = storage.load_data()
        user_map = data.setdefault("topic_checklist", {}).setdefault(clean_pid, {})
        if clean_status == "todo":
            user_map.pop(payload.topic_id, None)
        else:
            user_map[payload.topic_id] = clean_status
        storage.save_data(data)
    return {"ok": True, "player_id": clean_pid, "topic_id": payload.topic_id, "status": clean_status}


@router.post("/{player_id}/bulk")
async def bulk_update_user_checklist(player_id: str, payload: ChecklistBulkUpdateRequest):
    clean_pid = str(player_id).strip().lower().replace(" ", "_")
    saved = 0
    for tid, st_val in (payload.updates or {}).items():
        clean_status = st_val if st_val in ("todo", "preparing", "done") else "todo"
        if is_db_connected():
            if db_set_topic_checklist_status(clean_pid, tid, clean_status):
                saved += 1
        else:
            data = storage.load_data()
            user_map = data.setdefault("topic_checklist", {}).setdefault(clean_pid, {})
            if clean_status == "todo":
                user_map.pop(tid, None)
            else:
                user_map[tid] = clean_status
            storage.save_data(data)
            saved += 1
    return {"ok": True, "player_id": clean_pid, "updated": saved}
