"""UE 101 course text. This space is not a student's memory."""

from __future__ import annotations

COURSE_ID = "ue-101"
COURSE_SPACE = "course:ue-101"

# Working text for this tutor. It is not the school booklet.
COURSE_PASSAGES = (
    {
        "id": "alliance",
        "title": "Alliance thérapeutique",
        "text": (
            "L’alliance thérapeutique, en UE 101, se tient tant que l’étudiant "
            "reçoit la personne avant de conclure. Le lien se juge à cette "
            "attente, pas à la vitesse du conseil."
        ),
    },
    {
        "id": "ne-pas-conclure",
        "title": "Nommer la demande",
        "text": (
            "Le livret de l’UE 101 demande de ne pas conclure avant d’avoir "
            "nommé la demande. Écouter ce qui amène la personne vient avant "
            "le jugement et avant le conseil."
        ),
    },
    {
        "id": "processus",
        "title": "Processus psychiques",
        "text": (
            "Les processus psychiques de niveau 1 montrent comment une personne "
            "protège un lien encore fragile : méfiance, peur du jugement, retrait "
            "quand elle se sent déjà classée."
        ),
    },
    {
        "id": "quaderi",
        "title": "Présentation, Pr Quaderi",
        "text": (
            "La présentation du professeur Quaderi ouvre l’UE 101, Développement "
            "psychique. Le psychisme s’y lit dans la relation, pas dans un "
            "diagnostic posé dès les premiers mots."
        ),
    },
    {
        "id": "patient",
        "title": "Patient",
        "text": (
            "Je ne vois pas pourquoi je devrais vous faire confiance. "
            "Vous allez me juger."
        ),
    },
)

# The server owns this order. Video length and watch rules are not set here.
LESSON_STEPS = (
    {"id": "hello", "label": "Bonjour"},
    {"id": "presentation", "label": "Présentation"},
    {"id": "course", "label": "Cours"},
    {"id": "roleplay", "label": "Jeu de rôle"},
    {"id": "report", "label": "Compte rendu"},
)

PRESENTATION_TITLE = "Présentation, Pr Quaderi"
COURSE_VIDEO_TITLE = "Cours"

# Codes only. No prices and no video files. Only en_cours can be walked.
PATH_STEPS = (
    {"id": "ue-101", "label": "UE 101", "state": "en_cours"},
    {"id": "ue-102", "label": "UE 102", "state": "a_payer"},
    {"id": "ue-103", "label": "UE 103", "state": "verrouille"},
    {"id": "ue-104", "label": "UE 104", "state": "verrouille"},
    {"id": "ue-105", "label": "UE 105", "state": "verrouille"},
    {"id": "ue-106", "label": "UE 106", "state": "verrouille"},
    {"id": "ue-107", "label": "UE 107", "state": "verrouille"},
    {"id": "ue-108", "label": "UE 108", "state": "verrouille"},
    {"id": "ue-109", "label": "UE 109", "state": "verrouille"},
    {"id": "ue-202", "label": "UE 202", "state": "dispense"},
)

PATH_STATE_LABELS = {
    "en_cours": "En cours",
    "a_payer": "À payer",
    "verrouille": "Verrouillé",
    "dispense": "Dispensé",
}

SCORE_AXES = (
    {"id": "connection", "label": "Connection"},
    {"id": "work", "label": "Work"},
    {"id": "investment", "label": "Investment"},
    {"id": "success", "label": "Success"},
)
