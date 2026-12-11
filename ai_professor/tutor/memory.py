"""In-house tutor memory.

Each student has one vector space. Every message is stored in full.
Course text lives in a different space and is never written there.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from ai_professor.tutor.course_ue101 import COURSE_PASSAGES, COURSE_SPACE, PATH_STEPS

_DIM = 256
_TOKEN = re.compile(r"[0-9a-zàâäçéèêëîïôùûüœ]+", re.IGNORECASE)
SLOTS_SPACE = "module-slots"
_SLOT_KEYS = (
    "presentation_video",
    "course_video",
    "booklet",
    "rules",
    "patient_script",
)


def student_space_id(student_id: str) -> str:
    cleaned = (student_id or "").strip()
    if not cleaned or len(cleaned) > 128:
        raise ValueError("student_id")
    if any(piece in cleaned for piece in ("/", "\\", "..")):
        raise ValueError("student_id")
    return f"student:{cleaned}"


def embed(text: str) -> List[float]:
    """Bag-of-tokens vector. Same text always maps to the same point."""
    vector = [0.0] * _DIM
    for token in _TOKEN.findall((text or "").lower()):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "little") % _DIM
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return vector
    return [value / norm for value in vector]


def _cosine(left: List[float], right: List[float]) -> float:
    return sum(a * b for a, b in zip(left, right))


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def _public(record: dict) -> dict:
    hidden = {"vector"}
    return {key: value for key, value in record.items() if key not in hidden}


def default_store_path() -> Path:
    configured = os.getenv("TUTOR_MEMORY_DIR", "").strip()
    if configured:
        return Path(configured) / "store.json"
    root = Path(__file__).resolve().parents[2]
    return root / "var" / "tutor-memory" / "store.json"


class TutorMemory:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path is not None else default_store_path()
        self._lock = threading.Lock()
        self.spaces: Dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            self.spaces = json.loads(self.path.read_text(encoding="utf-8"))
        else:
            self.spaces = {}
        self.spaces[COURSE_SPACE] = {
            "kind": "course",
            "course_id": "ue-101",
            "records": [_course_record(passage) for passage in COURSE_PASSAGES],
        }
        self._ensure_slots()
        self._save()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(self.spaces, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(self.path)

    def _student_space(self, student_id: str) -> dict:
        space_id = student_space_id(student_id)
        space = self.spaces.setdefault(
            space_id,
            {
                "kind": "student",
                "student_id": student_id.strip(),
                "records": [],
                "lesson_step": "hello",
                "review": None,
                "display_name": "",
            },
        )
        if space.get("kind") != "student":
            raise ValueError("space")
        space.setdefault("lesson_step", "hello")
        space.setdefault("review", None)
        space.setdefault("display_name", "")
        space.setdefault("markers", {})
        space.setdefault("recording_consent", False)
        space.setdefault("interview", None)
        return space

    def ensure_opening(self, student_id: str, text: str, display_name: str = "") -> None:
        """Store the first tutor line once, even if two requests arrive together."""
        if text is None or text.strip() == "":
            raise ValueError("text")
        with self._lock:
            space = self._student_space(student_id)
            if display_name.strip():
                space["display_name"] = " ".join(display_name.split())
            if space["records"]:
                self._save()
                return
            space["records"].append(
                {
                    "id": uuid.uuid4().hex,
                    "role": "tutor",
                    "text": text,
                    "created_at": _now(),
                    "vector": embed(text),
                }
            )
            self._save()

    def lesson_step(self, student_id: str) -> str:
        with self._lock:
            space = self._student_space(student_id)
            return space.get("lesson_step") or "hello"

    def set_lesson_step(self, student_id: str, step: str) -> None:
        with self._lock:
            space = self._student_space(student_id)
            space["lesson_step"] = step
            markers = space.setdefault("markers", {})
            markers.setdefault(step, _now())
            self._save()

    def step_marker(self, student_id: str, step: str):
        with self._lock:
            space = self._student_space(student_id)
            return (space.get("markers") or {}).get(step)

    def mark_step(self, student_id: str, step: str) -> str:
        with self._lock:
            space = self._student_space(student_id)
            markers = space.setdefault("markers", {})
            if step not in markers:
                markers[step] = _now()
                self._save()
            return markers[step]

    def review_state(self, student_id: str):
        with self._lock:
            space = self._student_space(student_id)
            return space.get("review")

    def set_review(self, student_id: str, status: str) -> dict:
        if status not in ("waiting", "confirmed", "sent_back"):
            raise ValueError("review")
        with self._lock:
            space = self._student_space(student_id)
            review = {"status": status, "updated_at": _now()}
            space["review"] = review
            self._save()
            return dict(review)

    def shortcuts_for(self, student_id: str) -> List[dict]:
        space_id = student_space_id(student_id)
        with self._lock:
            space = self.spaces.get(space_id) or {}
            return [dict(item) for item in space.get("shortcuts") or []]

    def add_shortcut(self, student_id: str, module_id: str, reason: str) -> dict:
        cleaned = " ".join((reason or "").split())
        if not cleaned:
            raise ValueError("reason")
        record = {"module_id": module_id, "reason": cleaned, "created_at": _now()}
        with self._lock:
            space = self._student_space(student_id)
            space.setdefault("shortcuts", []).append(record)
            self._save()
        return dict(record)

    def all_shortcuts(self) -> List[dict]:
        with self._lock:
            found = []
            for space in self.spaces.values():
                if space.get("kind") != "student":
                    continue
                for item in space.get("shortcuts") or []:
                    found.append(
                        {
                            "student_id": space.get("student_id"),
                            "display_name": space.get("display_name") or space.get("student_id"),
                            "module_id": item.get("module_id"),
                            "reason": item.get("reason"),
                            "created_at": item.get("created_at"),
                        }
                    )
            return found

    def set_recording_consent(self, student_id: str, agreed: bool) -> bool:
        with self._lock:
            space = self._student_space(student_id)
            space["recording_consent"] = bool(agreed)
            self._save()
            return space["recording_consent"]

    def recording_consent(self, student_id: str) -> bool:
        space_id = student_space_id(student_id)
        with self._lock:
            space = self.spaces.get(space_id) or {}
            return bool(space.get("recording_consent"))

    def set_interview(self, student_id: str, transcript: str = None) -> dict:
        record = {
            "happened": True,
            "at": _now(),
            "transcript": transcript,
        }
        with self._lock:
            space = self._student_space(student_id)
            space["interview"] = record
            self._save()
        return dict(record)

    def module_slots(self) -> Dict[str, dict]:
        with self._lock:
            self._ensure_slots()
            modules = self.spaces[SLOTS_SPACE]["modules"]
            return {module_id: dict(slot) for module_id, slot in modules.items()}

    def module_slot(self, module_id: str) -> dict:
        slots = self.module_slots()
        if module_id not in slots:
            raise ValueError("module")
        return slots[module_id]

    def save_module_slot(self, module_id: str, fields: dict) -> dict:
        if module_id not in {step["id"] for step in PATH_STEPS}:
            raise ValueError("module")
        cleaned = {}
        for key in _SLOT_KEYS:
            if key not in fields:
                continue
            value = fields[key]
            if not isinstance(value, str):
                raise ValueError(key)
            value = value.strip()
            if len(value) > 20000:
                raise ValueError(key)
            if key.endswith("_video") and (".." in value or "\n" in value):
                raise ValueError(key)
            cleaned[key] = value
        with self._lock:
            self._ensure_slots()
            slot = self.spaces[SLOTS_SPACE]["modules"][module_id]
            slot.update(cleaned)
            self._save()
            return dict(slot)

    def activity_counts(self) -> Dict[str, int]:
        """Counts of stored student activity. Zero means that fact is absent."""
        connection = work = investment = success = 0
        with self._lock:
            for space in self.spaces.values():
                if space.get("kind") != "student":
                    continue
                for record in space.get("records") or []:
                    if record.get("role") == "student":
                        connection += 1
                markers = space.get("markers") or {}
                work += sum(1 for key in markers if key != "hello")
                if (space.get("interview") or {}).get("happened"):
                    investment += 1
                if (space.get("review") or {}).get("status") == "confirmed":
                    success += 1
        return {
            "connection": connection,
            "work": work,
            "investment": investment,
            "success": success,
        }

    def _ensure_slots(self) -> None:
        space = self.spaces.setdefault(SLOTS_SPACE, {"kind": "slots", "modules": {}})
        if space.get("kind") != "slots":
            raise ValueError("slots")
        modules = space.setdefault("modules", {})
        for step in PATH_STEPS:
            modules.setdefault(step["id"], _empty_slot())

    def students(self) -> List[dict]:
        with self._lock:
            found = []
            for space in self.spaces.values():
                if space.get("kind") != "student":
                    continue
                found.append(
                    {
                        "student_id": space.get("student_id"),
                        "display_name": space.get("display_name") or "",
                        "lesson_step": space.get("lesson_step") or "hello",
                        "review": space.get("review"),
                        "recording_consent": bool(space.get("recording_consent")),
                        "interview": space.get("interview"),
                        "messages": [_public(record) for record in space.get("records", [])],
                    }
                )
            return found

    def add_message(self, student_id: str, role: str, text: str) -> dict:
        if role not in ("student", "tutor", "interview"):
            raise ValueError("role")
        if text is None or text.strip() == "":
            raise ValueError("text")
        record = {
            "id": uuid.uuid4().hex,
            "role": role,
            "text": text,
            "created_at": _now(),
            "vector": embed(text),
        }
        with self._lock:
            space = self._student_space(student_id)
            space["records"].append(record)
            self._save()
        if record["text"] != text:
            raise RuntimeError("message was not stored in full")
        return _public(record)

    def list_messages(self, student_id: str) -> List[dict]:
        space_id = student_space_id(student_id)
        with self._lock:
            records = list(self.spaces.get(space_id, {}).get("records", []))
        return [_public(record) for record in records]

    def search(self, student_id: str, query: str, k: int = 4) -> List[dict]:
        return self._search(student_space_id(student_id), query, k)

    def search_course(self, query: str, k: int = 2) -> List[dict]:
        return self._search(COURSE_SPACE, query, k)

    def course_record(self, record_id: str):
        with self._lock:
            records = self.spaces.get(COURSE_SPACE, {}).get("records", [])
            for record in records:
                if record.get("id") == record_id:
                    return _public(record)
        return None

    def _search(self, space_id: str, query: str, k: int) -> List[dict]:
        with self._lock:
            records = list(self.spaces.get(space_id, {}).get("records", []))
        if not records or k <= 0:
            return []
        query_vector = embed(query)
        ranked = sorted(
            records,
            key=lambda record: _cosine(query_vector, record["vector"]),
            reverse=True,
        )
        return [_public(record) for record in ranked[:k]]

    def space_ids(self) -> List[str]:
        with self._lock:
            return sorted(self.spaces)


def _empty_slot() -> dict:
    return {key: "" for key in _SLOT_KEYS}


def _course_record(passage: dict) -> dict:
    return {
        "id": passage["id"],
        "role": "course",
        "title": passage["title"],
        "text": passage["text"],
        "vector": embed(passage["text"]),
    }
