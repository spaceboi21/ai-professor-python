"""UE 101 tutor routes. Memory is local to this process."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ai_professor.tutor.service import (
    admin_payload,
    continue_lesson,
    decide_review,
    grant_shortcut,
    history_payload,
    list_reviews,
    mark_interview,
    module_slots_payload,
    save_module_slot,
    set_recording_consent,
    path_payload,
    send_message,
    session_payload,
)

router = APIRouter()


class TutorMessageIn(BaseModel):
    student_id: str = Field(min_length=1, max_length=128)
    display_name: str = Field(default="", max_length=80)
    text: str = Field(min_length=1, max_length=8000)
    language: str = Field(default="fr", max_length=8)


class TutorContinueIn(BaseModel):
    student_id: str = Field(min_length=1, max_length=128)
    display_name: str = Field(default="", max_length=80)
    language: str = Field(default="fr", max_length=8)


class TutorReviewIn(BaseModel):
    student_id: str = Field(min_length=1, max_length=128)
    decision: str = Field(min_length=1, max_length=32)


class TutorShortcutIn(BaseModel):
    student_id: str = Field(min_length=1, max_length=128)
    module_id: str = Field(min_length=1, max_length=32)
    reason: str = Field(default="", max_length=500)


class RecordingIn(BaseModel):
    student_id: str = Field(min_length=1, max_length=128)
    agreed: bool = False


class InterviewIn(BaseModel):
    student_id: str = Field(min_length=1, max_length=128)
    transcript: str = Field(default="", max_length=20000)


class ModuleSlotIn(BaseModel):
    presentation_video: str = ""
    course_video: str = ""
    booklet: str = ""
    rules: str = ""
    patient_script: str = ""


@router.get("/ue-101/path")
async def ue101_path():
    return path_payload()


@router.get("/ue-101/session")
async def ue101_session(student_id: str, display_name: str = "", language: str = "fr"):
    try:
        return session_payload(student_id, display_name, language=language)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Étudiant invalide") from exc


@router.get("/ue-101/messages")
async def ue101_messages(student_id: str, display_name: str = ""):
    try:
        return history_payload(student_id, display_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Étudiant invalide") from exc


@router.post("/ue-101/messages")
async def ue101_send(body: TutorMessageIn):
    try:
        return send_message(body.student_id, body.display_name, body.text, language=body.language)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Message invalide") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail="Le tuteur ne répond pas.") from exc


@router.post("/ue-101/continue")
async def ue101_continue(body: TutorContinueIn):
    try:
        return continue_lesson(body.student_id, body.display_name, language=body.language)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Étape invalide") from exc


@router.get("/ue-101/reviews")
async def ue101_reviews():
    return list_reviews()


@router.post("/ue-101/reviews")
async def ue101_review(body: TutorReviewIn):
    try:
        return decide_review(body.student_id, body.decision)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Décision invalide") from exc


@router.post("/ue-101/recording")
async def ue101_recording(body: RecordingIn):
    try:
        return set_recording_consent(body.student_id, body.agreed)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Étudiant invalide") from exc


@router.post("/ue-101/interview")
async def ue101_interview(body: InterviewIn):
    try:
        return mark_interview(body.student_id, body.transcript)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Entretien invalide") from exc


@router.get("/modules")
async def tutor_modules():
    return module_slots_payload()


@router.put("/modules/{module_id}")
async def tutor_module_slot(module_id: str, body: ModuleSlotIn):
    try:
        return save_module_slot(module_id, body.dict())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Module invalide") from exc


@router.get("/admin")
async def tutor_admin():
    return admin_payload()


@router.post("/admin/shortcut")
async def tutor_shortcut(body: TutorShortcutIn):
    try:
        return grant_shortcut(body.student_id, body.module_id, body.reason)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="A written reason is required") from exc
