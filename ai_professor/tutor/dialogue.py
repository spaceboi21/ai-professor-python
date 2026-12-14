"""French replies for the UE 101 tutor.

Course passages may be read. They are not copied into the reply that
gets stored in the student's space.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from ai_professor.tutor.course_ue101 import COURSE_PASSAGES


def opening_text(display_name: str) -> str:
    name = " ".join((display_name or "").split())
    hello = f"Bonjour {name}." if name else "Bonjour."
    return f"{hello} En UE 101, la notion d’alliance est encore fragile."


def _has_key() -> bool:
    key = os.getenv("OPENAI_API_KEY", "").strip()
    return bool(key) and not key.startswith("your-")


def compose_reply(
    display_name: str,
    user_text: str,
    priors: list,
    passages: list,
) -> str:
    # The stored-message fallback is only for a machine with no key.
    if not _has_key():
        answer = fallback_reply(user_text, priors, passages)
        if _embeds_course(answer):
            answer = (
                "Je garde votre message. "
                "En UE 101, nommez la demande du patient avant de conclure."
            )
        return answer
    answer = _from_model(display_name, user_text, priors, passages)
    if answer and _embeds_course(answer):
        answer = _from_model(
            display_name,
            user_text,
            priors,
            passages,
            forbid_copy=True,
        )
    if not answer or _embeds_course(answer):
        raise RuntimeError("model")
    return answer


def fallback_reply(user_text: str, priors: list, passages: list) -> str:
    prior = next((item for item in priors if item.get("role") == "student"), None)
    focus = _focus(passages[0]["id"] if passages else "")
    parts = []
    if prior:
        parts.append(f"Je garde ce que vous aviez écrit : « {_quote(prior['text'])} ».")
    parts.append(f"Là, vous dites : « {_quote(user_text)} ».")
    parts.append(focus)
    parts.append("Que vient-il chercher, dans ses mots ?")
    return " ".join(parts)


def _focus(passage_id: str) -> str:
    if passage_id == "processus":
        return (
            "La méfiance protège un lien encore fragile. "
            "Restez sur ce qu’il craint, sans le rassurer trop vite."
        )
    if passage_id == "quaderi":
        return (
            "Le cadre du cours lit le psychisme dans la relation, "
            "pas dans un diagnostic posé d’emblée."
        )
    return "Nommez la demande du patient avant de conclure ou de conseiller."


def _quote(text: str, limit: int = 280) -> str:
    compact = " ".join((text or "").split())
    if len(compact) <= limit:
        return compact
    return compact[:limit].rstrip() + "…"


def _embeds_course(answer: str) -> bool:
    for passage in COURSE_PASSAGES:
        if passage["text"] and passage["text"] in answer:
            return True
    return False


def _from_model(
    display_name: str,
    user_text: str,
    priors: list,
    passages: list,
    forbid_copy: bool = False,
) -> str:
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key or key.startswith("your-"):
        return ""
    memory_lines = []
    for item in priors:
        memory_lines.append(f"{item.get('role', 'message')}: {item.get('text', '')}")
    course_lines = []
    for item in passages:
        title = item.get("title") or item.get("id")
        course_lines.append(f"{title}: {item.get('text', '')}")
    name = " ".join((display_name or "").split()) or "l'étudiant"
    payload = {
        "model": os.getenv("DEFAULT_CHAT_MODEL", "gpt-4o"),
        "temperature": 0.4,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Tu es le tuteur de l'UE 101, Développement psychique, "
                    "à la Haute École de Psychothérapie. "
                    "Tu vouvoies, en français, en phrases courtes. "
                    "Tu t'appuies sur les messages déjà gardés de cet étudiant "
                    "et sur les extraits de cours. "
                    "Ces extraits ne sont pas des paroles de l'étudiant : "
                    "ne les recopie pas. "
                    "Ne pose pas de diagnostic. "
                    "Ramène à l'alliance : nommer la demande avant de conclure."
                    + (
                        " Le message précédent recopiait un extrait : réponds sans aucune citation du cours."
                        if forbid_copy
                        else ""
                    )
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Étudiant: {name}\n\n"
                    "Mémoire (messages entiers) :\n"
                    + ("\n".join(memory_lines) or "(aucun message antérieur)")
                    + "\n\nCours, tenu à part :\n"
                    + ("\n".join(course_lines) or "(aucun extrait)")
                    + f"\n\nMessage à répondre :\n{user_text}"
                ),
            },
        ],
    }
    request = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError):
        return ""
    try:
        return body["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, AttributeError):
        return ""
