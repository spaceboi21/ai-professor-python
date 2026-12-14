"""Checks for UE 101 memory. Run: python -m ai_professor.tutor.checks"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from ai_professor.tutor.course_ue101 import COURSE_PASSAGES, COURSE_SPACE
from ai_professor.tutor.memory import TutorMemory, embed
from ai_professor.tutor import dialogue
from ai_professor.tutor.service import (
    admin_payload,
    continue_lesson,
    decide_review,
    grant_shortcut,
    history_payload,
    list_reviews,
    mark_interview,
    module_slots_payload,
    path_payload,
    save_module_slot,
    send_message,
    set_recording_consent,
)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    os.environ.pop("TUTOR_PAYMENT_ENABLED", None)
    with tempfile.TemporaryDirectory() as folder:
        store = TutorMemory(Path(folder) / "store.json")
        blank = admin_payload(store)
        check(all(score["value"] is None for score in blank["scores"]), "a score was set with no activity")
        slots = module_slots_payload(store)
        check(len(slots["modules"]) == 10, "module slots are not the ten modules")
        check(
            all(
                not item["booklet"]
                and not item["rules"]
                and not item["patient_script"]
                and not item["presentation_video"]
                and not item["course_video"]
                for item in slots["modules"]
            ),
            "a module slot was prefilled",
        )
        long_text = "Première ligne.\nDeuxième ligne, avec l’alliance et un espace final.  "
        sent = send_message("student-a", "Camille", long_text, store=store)
        check(sent["student_message"]["text"] == long_text, "student message was shortened")
        check(sent["vector_space"] == "student:student-a", "vector space id")
        check(sent["course_space"] == COURSE_SPACE, "course space id")

        other = "Le xylophone violet 9f3a n’appartient qu’à Léa."
        send_message("student-b", "Léa", other, store=store)
        visible_to_a = " ".join(item["text"] for item in store.list_messages("student-a"))
        check(other not in visible_to_a, "student spaces leaked")
        found = store.search("student-a", "xylophone violet", k=4)
        check(all(other not in item["text"] for item in found), "search crossed spaces")

        course_blob = " ".join(item["text"] for item in store.search_course("alliance demande", k=4))
        check("nommé la demande" in course_blob, "course text was not retrieved")
        for passage in COURSE_PASSAGES:
            check(passage["text"] not in visible_to_a, "course text entered student memory")

        history = history_payload("student-a", "Camille", store=store)
        check(history["messages"][0]["role"] == "tutor", "opening missing")
        check(len(history["messages"]) == 3, "history dropped a message")
        path = path_payload()
        check(len(path["steps"]) == 10, "the path is not ten modules")
        check(sum(1 for step in path["steps"] if step["open"]) == 1, "more than one module is open")
        check(path["payment_enabled"] is False, "payment should be off")
        payable = next(step for step in path["steps"] if step["status"] == "À payer")
        check(payable["payment_enabled"] is False, "payable step is armed")
        check("amount" not in payable and "checkout_url" not in payable, "a price or charge was invented")
        locked = [step for step in path["steps"] if step["state"] == "verrouille"]
        check(len(locked) == 7, "locked modules missing")
        admin = admin_payload(store)
        scored = {item["id"]: item["value"] for item in admin["scores"]}
        check(scored["connection"] == 2, "stored messages did not count as connection")
        check(scored["work"] is None, "work was set before a lesson step")
        check(scored["investment"] is None, "investment was set with no interview")
        check(scored["success"] is None, "success was set with no confirmation")
        lodged = save_module_slot(
            "ue-109",
            {"booklet": "Le professeur a déposé le livret.", "patient_script": "Script déposé."},
            store,
        )
        check(lodged["booklet"].startswith("Le professeur"), "the booklet was not kept")
        after_slot = " ".join(item["text"] for item in store.list_messages("student-a"))
        check("livret" not in after_slot.lower(), "booklet entered student memory")
        check("Script déposé" not in (store.course_record("patient") or {}).get("text", ""), "course patient was replaced")
        check(store.module_slot("ue-101")["patient_script"] == "", "UE 101 script was invented")
        check(admin["charging_enabled"] is False, "charging is on")
        check(admin["payments"][0]["status"] == "À payer", "payment list lost À payer")
        try:
            grant_shortcut("student-a", "ue-103", "   ", store=store)
            check(False, "a blank reason was accepted")
        except ValueError:
            pass
        saved = grant_shortcut("student-a", "ue-103", "Dispense écrite pour l'essai.", store=store)
        check(saved["reason"].startswith("Dispense"), "the reason was not kept")
        waived = path_payload("student-a", store)
        ue103 = next(step for step in waived["steps"] if step["id"] == "ue-103")
        check(ue103["status"] == "Dispensé" and ue103["open"] is False, "the shortcut did not stay closed")
        hidden = "Le professeur a noté des mots qui ne doivent pas être gardés."
        refused = mark_interview("student-c", hidden, store=store)
        check(refused["happened"] is True and refused["transcript"] is None, "a transcript was kept without consent")
        check(hidden not in " ".join(item["text"] for item in store.list_messages("student-c")), "transcript entered memory without consent")
        set_recording_consent("student-c", True, store=store)
        kept = "Entretien : l'étudiant a nommé la demande avant de conclure."
        accepted = mark_interview("student-c", kept, store=store)
        check(accepted["transcript"] == kept, "the agreed transcript was not stored in full")
        check(any(item["role"] == "interview" and item["text"] == kept for item in store.list_messages("student-c")), "transcript missing from student memory")

        early = continue_lesson("student-a", "Camille", store=store)
        early_types = [item["type"] for item in early["timeline"]]
        check(early_types[0] == "message" and early_types[-1] == "video", "a message jumped past the video")
        continue_lesson("student-a", "Camille", store=store)
        arrived = continue_lesson("student-a", "Camille", store=store)
        check(arrived["current_step"] == "roleplay", "early messages did not reach the patient")
        skipped = continue_lesson("student-a", "Camille", store=store)
        check(skipped["current_step"] == "roleplay", "an old message skipped the patient")

        walked = continue_lesson("student-c", "Camille", store=store)
        check(walked["current_step"] == "presentation", "server did not own the next step")
        titles = [item.get("title") for item in walked["timeline"] if item["type"] == "video"]
        check(titles == ["Présentation, Pr Quaderi"], "presentation video missing")
        shown = next(item.get("text", "") for item in walked["timeline"] if item["type"] == "video")
        check("Quaderi" in shown, "presentation has no course text")
        check(shown not in " ".join(item["text"] for item in store.list_messages("student-c")), "course text entered student memory")
        walked = continue_lesson("student-c", "Camille", store=store)
        check(walked["current_step"] == "course", "course video step missing")
        walked = continue_lesson("student-c", "Camille", store=store)
        check(walked["current_step"] == "roleplay", "role-play step missing")
        patient = next(item["text"] for item in walked["timeline"] if item["type"] == "patient")
        stored = " ".join(item["text"] for item in store.list_messages("student-c"))
        check(patient not in stored, "patient line was copied into student memory")
        held = continue_lesson("student-c", "Camille", store=store)
        check(held["current_step"] == "roleplay", "role-play advanced with no reply")
        send_message("student-c", "Camille", "Je peux d’abord écouter.", store=store)
        reported = continue_lesson("student-c", "Camille", store=store)
        check(reported["current_step"] == "report", "report step missing")
        quoted = list_reviews(store)["reviews"]
        camille = next(row for row in quoted if row["student_id"] == "student-c")
        check(camille["quotes"] == ["Je peux d’abord écouter."], "the report quoted lines from before the patient")
        decision = decide_review("student-c", "confirm", store=store)
        check(decision["status"] == "confirmed", "confirm did not stick")
        confirmed = {item["id"]: item["value"] for item in admin_payload(store)["scores"]}
        check(confirmed["success"] == 1, "a confirmation did not count")
        check(confirmed["investment"] == 1, "a stored interview did not count")
        seen = history_payload("student-c", "Camille", store=store)
        report = next(item for item in seen["timeline"] if item["type"] == "report")
        check(report["label"] == "Confirmé", "the student cannot see the confirmation")
        sent_back = decide_review("student-c", "send_back", store=store)
        check(sent_back["status"] == "sent_back", "send-back did not stick")
        returned_scores = {item["id"]: item["value"] for item in admin_payload(store)["scores"]}
        check(returned_scores["success"] is None, "send-back was counted as success")
        returned = history_payload("student-c", "Camille", store=store)
        check(returned["composer"] is True, "send-back left the student with no reply")
        check(
            next(item["label"] for item in returned["timeline"] if item["type"] == "report") == "Renvoyé",
            "the student cannot see the send-back",
        )
        reloaded = TutorMemory(store.path)
        again = " ".join(item["text"] for item in reloaded.list_messages("student-a"))
        check(long_text in again, "reload lost the full message")
        check(COURSE_SPACE in reloaded.space_ids(), "course space missing on reload")
        check("student:student-a" in reloaded.space_ids(), "student space missing")
        check("student:student-b" in reloaded.space_ids(), "second student space missing")

        alliance = embed("alliance thérapeutique et la demande du patient")
        unrelated = embed("xylophone violet 9f3a")
        course_vector = embed(COURSE_PASSAGES[1]["text"])

        def cosine(left, right):
            return sum(a * b for a, b in zip(left, right))

        check(
            cosine(alliance, course_vector) > cosine(unrelated, course_vector),
            "vector space did not rank the course wording",
        )

    os.environ.pop("OPENAI_API_KEY", None)
    quiet = dialogue.compose_reply("Camille", "Je peux écouter d'abord.", [], [])
    check("Là, vous dites" in quiet, "the no-key path left the fallback")
    os.environ["OPENAI_API_KEY"] = "sk-test-not-a-real-key"
    original = dialogue._from_model

    def model_reply(*_args, **_kwargs):
        return "Restez sur ce qu'il vient chercher, avant de conclure."

    dialogue._from_model = model_reply
    try:
        spoken = dialogue.compose_reply("Camille", "Je peux écouter d'abord.", [], [])
    finally:
        dialogue._from_model = original
        os.environ.pop("OPENAI_API_KEY", None)
    check("Là, vous dites" not in spoken, "a configured key still used the fallback")
    check(spoken.startswith("Restez"), "the model reply was replaced")
    print("ue-101 memory checks passed")


if __name__ == "__main__":
    main()
