"""UE 101 tutor turns. Writes student memory only."""

from __future__ import annotations

import threading

from ai_professor.tutor.course_ue101 import CLIP, COURSE_SPACE, PATH_STEPS
from ai_professor.tutor.dialogue import compose_reply, opening_text
from ai_professor.tutor.memory import TutorMemory, student_space_id

_store = None
_store_lock = threading.Lock()


def get_store() -> TutorMemory:
    global _store
    with _store_lock:
        if _store is None:
            _store = TutorMemory()
        return _store


def path_payload() -> dict:
    return {"course_id": "ue-101", "steps": list(PATH_STEPS)}


def history_payload(student_id: str, display_name: str, store: TutorMemory = None) -> dict:
    memory = store or get_store()
    space_id = student_space_id(student_id)
    _ensure_opening(memory, student_id, display_name)
    return {
        "vector_space": space_id,
        "course_space": COURSE_SPACE,
        "clip": dict(CLIP),
        "messages": memory.list_messages(student_id),
    }


def send_message(
    student_id: str,
    display_name: str,
    text: str,
    store: TutorMemory = None,
) -> dict:
    memory = store or get_store()
    space_id = student_space_id(student_id)
    if text is None or text.strip() == "":
        raise ValueError("text")
    _ensure_opening(memory, student_id, display_name)
    student_message = memory.add_message(student_id, "student", text)
    if student_message["text"] != text:
        raise RuntimeError("message was not stored in full")
    priors = [
        item
        for item in memory.search(student_id, text, k=6)
        if item["id"] != student_message["id"]
    ]
    passages = memory.search_course(text, k=2)
    answer = compose_reply(display_name, text, priors, passages)
    tutor_message = memory.add_message(student_id, "tutor", answer)
    return {
        "vector_space": space_id,
        "course_space": COURSE_SPACE,
        "student_message": student_message,
        "tutor_message": tutor_message,
    }


def _ensure_opening(memory: TutorMemory, student_id: str, display_name: str) -> None:
    memory.ensure_opening(student_id, opening_text(display_name))
