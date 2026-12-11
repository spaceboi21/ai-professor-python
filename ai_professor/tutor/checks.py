"""Checks for UE 101 memory. Run: python -m ai_professor.tutor.checks"""

from __future__ import annotations

import tempfile
from pathlib import Path

from ai_professor.tutor.course_ue101 import COURSE_PASSAGES, COURSE_SPACE
from ai_professor.tutor.memory import TutorMemory, embed
from ai_professor.tutor.service import history_payload, send_message


def check(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        store = TutorMemory(Path(folder) / "store.json")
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
    print("ue-101 memory checks passed")


if __name__ == "__main__":
    main()
