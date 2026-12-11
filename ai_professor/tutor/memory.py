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

from ai_professor.tutor.course_ue101 import COURSE_PASSAGES, COURSE_SPACE

_DIM = 256
_TOKEN = re.compile(r"[0-9a-zàâäçéèêëîïôùûüœ]+", re.IGNORECASE)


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
    return datetime.now().astimezone().isoformat(timespec="seconds")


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
        self._save()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(self.spaces, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(self.path)

    def ensure_opening(self, student_id: str, text: str) -> None:
        """Store the first tutor line once, even if two requests arrive together."""
        space_id = student_space_id(student_id)
        if text is None or text.strip() == "":
            raise ValueError("text")
        with self._lock:
            space = self.spaces.setdefault(
                space_id,
                {"kind": "student", "student_id": student_id.strip(), "records": []},
            )
            if space.get("kind") != "student":
                raise ValueError("space")
            if space["records"]:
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

    def add_message(self, student_id: str, role: str, text: str) -> dict:
        if role not in ("student", "tutor"):
            raise ValueError("role")
        if text is None or text.strip() == "":
            raise ValueError("text")
        space_id = student_space_id(student_id)
        record = {
            "id": uuid.uuid4().hex,
            "role": role,
            "text": text,
            "created_at": _now(),
            "vector": embed(text),
        }
        with self._lock:
            space = self.spaces.setdefault(
                space_id,
                {"kind": "student", "student_id": student_id.strip(), "records": []},
            )
            if space.get("kind") != "student":
                raise ValueError("space")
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


def _course_record(passage: dict) -> dict:
    return {
        "id": passage["id"],
        "role": "course",
        "title": passage["title"],
        "text": passage["text"],
        "vector": embed(passage["text"]),
    }
