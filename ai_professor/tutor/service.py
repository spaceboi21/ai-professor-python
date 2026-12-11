"""UE 101 tutor turns. Writes student memory only."""

from __future__ import annotations

import os
import threading

from ai_professor.tutor.course_ue101 import (
    COURSE_SPACE,
    COURSE_VIDEO_TITLE,
    LESSON_STEPS,
    PATH_STEPS,
    PRESENTATION_TITLE,
)
from ai_professor.tutor.dialogue import compose_reply, opening_text
from ai_professor.tutor.memory import TutorMemory, student_space_id

_store = None
_store_lock = threading.Lock()

_STEP_IDS = tuple(step["id"] for step in LESSON_STEPS)
_REPORT_LABELS = {
    "waiting": "En attente",
    "confirmed": "Confirmé",
    "sent_back": "Renvoyé",
}


def get_store() -> TutorMemory:
    global _store
    with _store_lock:
        if _store is None:
            _store = TutorMemory()
        return _store


def payment_enabled() -> bool:
    return os.getenv("TUTOR_PAYMENT_ENABLED", "").strip().lower() in {"1", "true", "yes"}


def path_payload() -> dict:
    enabled = payment_enabled()
    steps = []
    for step in PATH_STEPS:
        item = dict(step)
        item["payment_enabled"] = bool(enabled and step["status"] == "À payer")
        steps.append(item)
    return {"course_id": "ue-101", "payment_enabled": enabled, "steps": steps}


def history_payload(student_id: str, display_name: str, store: TutorMemory = None) -> dict:
    return session_payload(student_id, display_name, store)


def session_payload(student_id: str, display_name: str, store: TutorMemory = None) -> dict:
    memory = store or get_store()
    _ensure_opening(memory, student_id, display_name)
    step = memory.lesson_step(student_id)
    messages = memory.list_messages(student_id)
    review = memory.review_state(student_id)
    return _session(memory, student_id, step, messages, review)


def send_message(
    student_id: str,
    display_name: str,
    text: str,
    store: TutorMemory = None,
) -> dict:
    memory = store or get_store()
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
    passages = [
        item
        for item in memory.search_course(text, k=3)
        if item.get("id") != "patient"
    ]
    answer = compose_reply(display_name, text, priors, passages)
    tutor_message = memory.add_message(student_id, "tutor", answer)
    session = session_payload(student_id, display_name, memory)
    session["student_message"] = student_message
    session["tutor_message"] = tutor_message
    return session


def continue_lesson(student_id: str, display_name: str, store: TutorMemory = None) -> dict:
    memory = store or get_store()
    _ensure_opening(memory, student_id, display_name)
    current = memory.lesson_step(student_id)
    index = _STEP_IDS.index(current) if current in _STEP_IDS else 0
    if current == "roleplay":
        messages = memory.list_messages(student_id)
        if not any(item["role"] == "student" for item in messages):
            return session_payload(student_id, display_name, memory)
    if index >= len(_STEP_IDS) - 1:
        return session_payload(student_id, display_name, memory)
    nxt = _STEP_IDS[index + 1]
    memory.set_lesson_step(student_id, nxt)
    if nxt == "report" and not memory.review_state(student_id):
        memory.set_review(student_id, "waiting")
    return session_payload(student_id, display_name, memory)


def list_reviews(store: TutorMemory = None) -> dict:
    memory = store or get_store()
    rows = []
    for student in memory.students():
        if student["lesson_step"] != "report":
            continue
        quotes = [item["text"] for item in student["messages"] if item["role"] == "student"]
        review = student["review"] or {"status": "waiting"}
        rows.append(
            {
                "student_id": student["student_id"],
                "display_name": student["display_name"] or student["student_id"],
                "status": review.get("status") or "waiting",
                "quotes": quotes,
            }
        )
    return {"reviews": rows}


def decide_review(student_id: str, decision: str, store: TutorMemory = None) -> dict:
    memory = store or get_store()
    if decision not in {"confirm", "send_back"}:
        raise ValueError("decision")
    if memory.lesson_step(student_id) != "report":
        raise ValueError("step")
    status = "confirmed" if decision == "confirm" else "sent_back"
    review = memory.set_review(student_id, status)
    return {"student_id": student_id.strip(), "status": review["status"]}


def _ensure_opening(memory: TutorMemory, student_id: str, display_name: str) -> None:
    memory.ensure_opening(student_id, opening_text(display_name), display_name)


def _session(memory: TutorMemory, student_id: str, step: str, messages: list, review) -> dict:
    index = _STEP_IDS.index(step) if step in _STEP_IDS else 0
    patient = None
    if index >= _STEP_IDS.index("roleplay"):
        passage = memory.course_record("patient")
        if passage:
            patient = {"text": passage["text"]}
    report = None
    if step == "report":
        status = (review or {}).get("status") or "waiting"
        report = {"status": status, "label": _REPORT_LABELS.get(status, "En attente")}
    student_spoke = any(item["role"] == "student" for item in messages)
    continue_allowed = step in {"hello", "presentation", "course"} or (step == "roleplay" and student_spoke)
    return {
        "vector_space": student_space_id(student_id),
        "course_space": COURSE_SPACE,
        "current_step": step,
        "steps": [
            {
                "id": item["id"],
                "label": item["label"],
                "state": _state(index, position),
            }
            for position, item in enumerate(LESSON_STEPS)
        ],
        "timeline": _timeline(messages, index, patient, report),
        "messages": messages,
        "continue_allowed": continue_allowed,
        "composer": step == "roleplay",
        "path": path_payload(),
    }


def _state(current_index: int, position: int) -> str:
    if position < current_index:
        return "done"
    if position == current_index:
        return "current"
    return "ahead"


def _timeline(messages: list, index: int, patient, report) -> list:
    hello = messages[:1]
    rest = messages[1:]
    items = [{"type": "message", "message": item} for item in hello]
    if index >= _STEP_IDS.index("presentation"):
        items.append({"type": "video", "id": "presentation", "title": PRESENTATION_TITLE})
    if index >= _STEP_IDS.index("course"):
        items.append({"type": "video", "id": "course", "title": COURSE_VIDEO_TITLE})
    if patient and index >= _STEP_IDS.index("roleplay"):
        items.append({"type": "patient", "text": patient["text"]})
    items.extend({"type": "message", "message": item} for item in rest)
    if report and index >= _STEP_IDS.index("report"):
        items.append({"type": "report", "status": report["status"], "label": report["label"]})
    return items
