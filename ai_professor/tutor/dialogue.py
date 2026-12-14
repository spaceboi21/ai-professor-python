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


def _language(language: str) -> str:
    return "en" if (language or "").lower().startswith("en") else "fr"


def opening_text(display_name: str, language: str = "fr") -> str:
    name = " ".join((display_name or "").split())
    if _language(language) == "en":
        hello = f"Hello {name}." if name else "Hello."
        return f"{hello} In UE 101, the therapeutic alliance is still fragile."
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
    language: str = "fr",
) -> str:
    # The stored-message fallback is only for a machine with no key.
    if not _has_key():
        answer = fallback_reply(user_text, priors, passages, language)
        if _embeds_course(answer):
            answer = (
                "I am keeping your message. "
                "In UE 101, name the patient's request before you conclude."
                if _language(language) == "en"
                else "Je garde votre message. "
                "En UE 101, nommez la demande du patient avant de conclure."
            )
        return answer
    answer = _from_model(display_name, user_text, priors, passages, language=language)
    if answer and _embeds_course(answer):
        answer = _from_model(
            display_name,
            user_text,
            priors,
            passages,
            forbid_copy=True,
            language=language,
        )
    if not answer or _embeds_course(answer):
        raise RuntimeError("model")
    return answer


def fallback_reply(user_text: str, priors: list, passages: list, language: str = "fr") -> str:
    prior = next((item for item in priors if item.get("role") == "student"), None)
    focus = _focus(passages[0]["id"] if passages else "", language)
    parts = []
    if _language(language) == "en":
        if prior:
            parts.append(f"I am keeping what you wrote: “{_quote(prior['text'])}”.")
        parts.append(f"Now you say: “{_quote(user_text)}”.")
        parts.append(focus)
        parts.append("What is he coming for, in his own words?")
        return " ".join(parts)
    if prior:
        parts.append(f"Je garde ce que vous aviez écrit : « {_quote(prior['text'])} ».")
    parts.append(f"Là, vous dites : « {_quote(user_text)} ».")
    parts.append(focus)
    parts.append("Que vient-il chercher, dans ses mots ?")
    return " ".join(parts)


def _focus(passage_id: str, language: str = "fr") -> str:
    english = _language(language) == "en"
    if passage_id == "processus":
        if english:
            return (
                "Mistrust protects a bond that is still fragile. "
                "Stay with what he fears, without reassuring him too quickly."
            )
        return (
            "La méfiance protège un lien encore fragile. "
            "Restez sur ce qu’il craint, sans le rassurer trop vite."
        )
    if passage_id == "quaderi":
        if english:
            return (
                "The course reads the psyche in the relationship, "
                "not in a diagnosis made at the outset."
            )
        return (
            "Le cadre du cours lit le psychisme dans la relation, "
            "pas dans un diagnostic posé d’emblée."
        )
    if english:
        return "Name the patient's request before you conclude or give advice."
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
    language: str = "fr",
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
                    (
                        "You are the UE 101 tutor at the Haute École de Psychothérapie. "
                        "Reply in English, in two short sentences, to the student's latest sentence only. "
                        "Do not mention how you are unless that latest sentence asks how you are. "
                        "Never start with \"I'm doing well\", \"I am well\", \"Hello\", or \"I'm here to help\". "
                        "Do not copy an earlier tutor opening. "
                        "Do not ask how you can assist. "
                        "Stay with the course excerpts already given: name the patient's request before concluding. "
                        "Do not copy those excerpts. Do not add any other course fact. "
                        "Do not diagnose."
                        + (
                            " The previous reply copied an excerpt: answer with no quotation from the course."
                            if forbid_copy
                            else ""
                        )
                    )
                    if _language(language) == "en"
                    else (
                        "Tu es le tuteur de l'UE 101 à la Haute École de Psychothérapie. "
                        "Réponds en français, en deux phrases courtes, au vouvoiement, "
                        "à la dernière phrase de l'étudiant seulement. "
                        "Ne dis pas comment tu vas, sauf si cette dernière phrase le demande. "
                        "Ne commence jamais par « Je vais bien », « Bonjour » ou « Je suis là pour aider ». "
                        "Ne recopie pas une ouverture précédente du tuteur. "
                        "Ne demande pas comment tu peux aider. "
                        "Reste sur les extraits déjà donnés : nommer la demande du patient avant de conclure. "
                        "Ne recopie pas ces extraits. N'ajoute aucun autre fait de cours. "
                        "Ne pose pas de diagnostic."
                        + (
                            " Le message précédent recopiait un extrait : réponds sans aucune citation du cours."
                            if forbid_copy
                            else ""
                        )
                    )
                ),
            },
            {
                "role": "user",
                "content": (
                    (
                        f"Student: {name}\n\n"
                        "Stored conversation:\n"
                        + ("\n".join(memory_lines) or "(none yet)")
                        + "\n\nCourse excerpts, kept apart:\n"
                        + ("\n".join(course_lines) or "(none)")
                        + f"\n\nAnswer only this sentence. Do not start by saying how you are:\n{user_text}"
                    )
                    if _language(language) == "en"
                    else (
                        f"Étudiant: {name}\n\n"
                        "Conversation déjà gardée :\n"
                        + ("\n".join(memory_lines) or "(aucun message antérieur)")
                        + "\n\nExtraits de cours, tenus à part :\n"
                        + ("\n".join(course_lines) or "(aucun extrait)")
                        + f"\n\nRéponds seulement à cette phrase. Ne commence pas en disant comment tu vas :\n{user_text}"
                    )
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
