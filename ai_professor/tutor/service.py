"""UE 101 tutor turns. Writes student memory only."""

from __future__ import annotations

import os
import threading

from ai_professor.tutor.course_ue101 import (
    COURSE_SPACE,
    COURSE_VIDEO_TITLE,
    LESSON_STEPS,
    PATH_STATE_LABELS,
    PATH_STEPS,
    PRESENTATION_TITLE,
    SCORE_AXES,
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


def path_payload(student_id: str = "", store: TutorMemory = None) -> dict:
    enabled = payment_enabled()
    waived = set()
    if student_id and store is not None:
        waived = {item["module_id"] for item in store.shortcuts_for(student_id)}
    steps = []
    for step in PATH_STEPS:
        state = step["state"]
        if step["id"] in waived and state != "en_cours":
            state = "dispense"
        steps.append(
            {
                "id": step["id"],
                "label": step["label"],
                "state": state,
                "status": PATH_STATE_LABELS[state],
                "open": state == "en_cours",
                "payment_enabled": bool(enabled and state == "a_payer"),
            }
        )
    return {"course_id": "ue-101", "payment_enabled": enabled, "steps": steps}


def history_payload(
    student_id: str,
    display_name: str,
    store: TutorMemory = None,
    language: str = "fr",
) -> dict:
    return session_payload(student_id, display_name, store, language)


def session_payload(
    student_id: str,
    display_name: str,
    store: TutorMemory = None,
    language: str = "fr",
) -> dict:
    memory = store or get_store()
    _ensure_opening(memory, student_id, display_name, language)
    step = memory.lesson_step(student_id)
    memory.mark_step(student_id, step)
    messages = memory.list_messages(student_id)
    review = memory.review_state(student_id)
    return _session(memory, student_id, step, messages, review)


def send_message(
    student_id: str,
    display_name: str,
    text: str,
    store: TutorMemory = None,
    language: str = "fr",
) -> dict:
    memory = store or get_store()
    if text is None or text.strip() == "":
        raise ValueError("text")
    _ensure_opening(memory, student_id, display_name, language)
    student_message = memory.add_message(student_id, "student", text)
    if student_message["text"] != text:
        raise RuntimeError("message was not stored in full")
    roleplay_at = memory.step_marker(student_id, "roleplay") or ""
    priors = [
        item
        for item in memory.list_messages(student_id)
        if item["id"] != student_message["id"]
        and (not roleplay_at or item["created_at"] >= roleplay_at)
    ][-6:]
    passages = [
        item
        for item in memory.search_course(text, k=3)
        if item.get("id") != "patient"
    ]
    answer = compose_reply(display_name, text, priors, passages, language)
    tutor_message = memory.add_message(student_id, "tutor", answer)
    if memory.lesson_step(student_id) == "report":
        memory.set_review(student_id, "waiting")
    session = session_payload(student_id, display_name, memory, language)
    session["student_message"] = student_message
    session["tutor_message"] = tutor_message
    return session


def continue_lesson(
    student_id: str,
    display_name: str,
    store: TutorMemory = None,
    language: str = "fr",
) -> dict:
    memory = store or get_store()
    _ensure_opening(memory, student_id, display_name, language)
    current = memory.lesson_step(student_id)
    index = _STEP_IDS.index(current) if current in _STEP_IDS else 0
    if current == "roleplay" and not _spoke_in_roleplay(memory, student_id):
        return session_payload(student_id, display_name, memory, language)
    if index >= len(_STEP_IDS) - 1:
        return session_payload(student_id, display_name, memory, language)
    nxt = _STEP_IDS[index + 1]
    memory.set_lesson_step(student_id, nxt)
    if nxt == "report" and not memory.review_state(student_id):
        memory.set_review(student_id, "waiting")
    return session_payload(student_id, display_name, memory, language)


def list_reviews(store: TutorMemory = None) -> dict:
    memory = store or get_store()
    rows = []
    for student in memory.students():
        if student["lesson_step"] != "report":
            continue
        marker = memory.step_marker(student["student_id"], "roleplay") or ""
        quotes = [
            item["text"]
            for item in student["messages"]
            if item["role"] == "student" and (not marker or item["created_at"] >= marker)
        ]
        review = student["review"] or {"status": "waiting"}
        interview = student.get("interview") or {"happened": False, "transcript": None}
        rows.append(
            {
                "student_id": student["student_id"],
                "display_name": student["display_name"] or student["student_id"],
                "status": review.get("status") or "waiting",
                "quotes": quotes,
                "recording_consent": bool(student.get("recording_consent")),
                "interview": {
                    "happened": bool(interview.get("happened")),
                    "transcript": interview.get("transcript"),
                },
            }
        )
    return {"reviews": rows}


def admin_payload(store: TutorMemory = None) -> dict:
    memory = store or get_store()
    path = path_payload()
    counts = memory.activity_counts()
    return {
        "scores": [
            {
                "id": axis["id"],
                "label": axis["label"],
                "value": counts[axis["id"]] or None,
            }
            for axis in SCORE_AXES
        ],
        "payments": [
            {
                "id": step["id"],
                "label": step["label"],
                "status": step["status"],
                "charging": False,
            }
            for step in path["steps"]
            if step["state"] == "a_payer"
        ],
        "charging_enabled": False,
        "shortcuts": memory.all_shortcuts(),
    }


def grant_shortcut(student_id: str, module_id: str, reason: str, store: TutorMemory = None) -> dict:
    memory = store or get_store()
    cleaned = " ".join((reason or "").split())
    if not cleaned:
        raise ValueError("reason")
    known = {step["id"] for step in PATH_STEPS}
    if module_id not in known or module_id == "ue-101":
        raise ValueError("module")
    record = memory.add_shortcut(student_id, module_id, cleaned)
    return {
        "student_id": student_id.strip(),
        "module_id": module_id,
        "reason": record["reason"],
    }


def module_slots_payload(store: TutorMemory = None) -> dict:
    memory = store or get_store()
    saved = memory.module_slots()
    return {
        "modules": [
            {
                "id": step["id"],
                "label": step["label"],
                **saved[step["id"]],
            }
            for step in PATH_STEPS
        ]
    }


def save_module_slot(module_id: str, fields: dict, store: TutorMemory = None) -> dict:
    memory = store or get_store()
    slot = memory.save_module_slot(module_id, fields)
    return {"id": module_id, **slot}


def set_recording_consent(student_id: str, agreed: bool, store: TutorMemory = None) -> dict:
    memory = store or get_store()
    value = memory.set_recording_consent(student_id, agreed)
    return {"student_id": student_id.strip(), "recording_consent": value}


def mark_interview(student_id: str, transcript: str = "", store: TutorMemory = None) -> dict:
    """Record that the interview happened. No model is called."""
    memory = store or get_store()
    _ensure_opening(memory, student_id, "")
    agreed = memory.recording_consent(student_id)
    saved = None
    if agreed:
        text = (transcript or "").strip()
        if text:
            memory.add_message(student_id, "interview", text)
            saved = text
    record = memory.set_interview(student_id, saved)
    return {
        "student_id": student_id.strip(),
        "happened": True,
        "recording_consent": agreed,
        "transcript": record["transcript"],
    }


def decide_review(student_id: str, decision: str, store: TutorMemory = None) -> dict:
    memory = store or get_store()
    if decision not in {"confirm", "send_back"}:
        raise ValueError("decision")
    if memory.lesson_step(student_id) != "report":
        raise ValueError("step")
    status = "confirmed" if decision == "confirm" else "sent_back"
    review = memory.set_review(student_id, status)
    return {"student_id": student_id.strip(), "status": review["status"]}


def _ensure_opening(
    memory: TutorMemory,
    student_id: str,
    display_name: str,
    language: str = "fr",
) -> None:
    memory.ensure_opening(student_id, opening_text(display_name, language), display_name)


def _session(memory: TutorMemory, student_id: str, step: str, messages: list, review) -> dict:
    index = _STEP_IDS.index(step) if step in _STEP_IDS else 0
    slot = {}
    try:
        slot = memory.module_slot("ue-101")
    except ValueError:
        slot = {}
    patient = None
    if index >= _STEP_IDS.index("roleplay"):
        script = (slot.get("patient_script") or "").strip()
        if script:
            patient = {"text": script}
        else:
            passage = memory.course_record("patient")
            if passage:
                patient = {"text": passage["text"]}
    report = None
    if step == "report":
        status = (review or {}).get("status") or "waiting"
        report = {"status": status, "label": _REPORT_LABELS.get(status, "En attente")}
    review_status = (review or {}).get("status")
    continue_allowed = step in {"hello", "presentation", "course"} or (
        step == "roleplay" and _spoke_in_roleplay(memory, student_id)
    )
    composer = step == "roleplay" or (step == "report" and review_status == "sent_back")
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
        "timeline": _timeline(
            messages,
            index,
            patient,
            report,
            memory.step_marker(student_id, "roleplay") or "",
            memory,
            slot,
        ),
        "messages": messages,
        "continue_allowed": continue_allowed,
        "composer": composer,
        "recording_consent": memory.recording_consent(student_id),
        "path": path_payload(student_id, memory),
    }


def _state(current_index: int, position: int) -> str:
    if position < current_index:
        return "done"
    if position == current_index:
        return "current"
    return "ahead"


def _spoke_in_roleplay(memory: TutorMemory, student_id: str) -> bool:
    marker = memory.step_marker(student_id, "roleplay")
    if not marker:
        return False
    return any(
        item["role"] == "student" and item["created_at"] >= marker
        for item in memory.list_messages(student_id)
    )


def _video(memory: TutorMemory, record_id: str, step_id: str, title: str, path: str = "") -> dict:
    passage = memory.course_record(record_id)
    item = {"type": "video", "id": step_id, "title": title}
    if passage and passage.get("text"):
        item["text"] = passage["text"]
    if path:
        item["path"] = path
    return item


def _timeline(
    messages: list,
    index: int,
    patient,
    report,
    roleplay_at: str = "",
    memory: TutorMemory = None,
    slot: dict = None,
) -> list:
    spoken = [item for item in messages if item.get("role") != "interview"]
    if roleplay_at:
        earlier = [item for item in spoken if item["created_at"] < roleplay_at]
        later = [item for item in spoken if item["created_at"] >= roleplay_at]
    else:
        earlier, later = spoken, []
    filled = slot or {}
    items = [{"type": "message", "message": item} for item in earlier]
    if index >= _STEP_IDS.index("presentation"):
        items.append(
            _video(
                memory,
                "quaderi",
                "presentation",
                PRESENTATION_TITLE,
                (filled.get("presentation_video") or "").strip(),
            )
        )
    if index >= _STEP_IDS.index("course"):
        items.append(
            _video(
                memory,
                "ne-pas-conclure",
                "course",
                COURSE_VIDEO_TITLE,
                (filled.get("course_video") or "").strip(),
            )
        )
        for key, title in (("booklet", "Livret"), ("rules", "Règles")):
            text = (filled.get(key) or "").strip()
            if text:
                items.append({"type": "text", "title": title, "text": text})
    if patient and index >= _STEP_IDS.index("roleplay"):
        items.append({"type": "patient", "text": patient["text"]})
    items.extend({"type": "message", "message": item} for item in later)
    if report and index >= _STEP_IDS.index("report"):
        items.append({"type": "report", "status": report["status"], "label": report["label"]})
    return items
