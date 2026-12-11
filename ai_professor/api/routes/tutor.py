"""UE 101 tutor routes. Memory is local to this process."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ai_professor.tutor.service import history_payload, path_payload, send_message

router = APIRouter()


class TutorMessageIn(BaseModel):
    student_id: str = Field(min_length=1, max_length=128)
    display_name: str = Field(default="", max_length=80)
    text: str = Field(min_length=1, max_length=8000)


@router.get("/ue-101/path")
async def ue101_path():
    return path_payload()


@router.get("/ue-101/messages")
async def ue101_messages(student_id: str, display_name: str = ""):
    try:
        return history_payload(student_id, display_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Étudiant invalide") from exc


@router.post("/ue-101/messages")
async def ue101_send(body: TutorMessageIn):
    try:
        return send_message(body.student_id, body.display_name, body.text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Message invalide") from exc
