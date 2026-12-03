"""Rédaction -> contrôle automatique -> relecture honnête -> réécriture (max 2 tours)."""
from . import db
from .config import settings
from .llm import complete_json
from .prompts import (DRAFT_SCHEMA, REVIEW_SCHEMA, draft_prompt, lint, review_prompt)

MAX_REVIEWS = 2


def passes(review: dict) -> bool:
    return review.get("score", 0) >= settings.review_min_score and not review.get("invented_facts")


def sent_history(conn, target_id) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM messages WHERE target_id=? AND status='sent' ORDER BY step", (target_id,)
    ).fetchall()
    return [dict(r) for r in rows]


def is_linkedin(target) -> bool:
    return target.get("kind") == "person" and not target.get("contact_email")


def review(profile, target, subject, body, step, history) -> dict:
    warnings = lint(subject, body, step, linkedin=is_linkedin(target))
    r = complete_json(review_prompt(profile, target, subject, body, step, history, warnings),
                      REVIEW_SCHEMA, "review")
    r["lint"] = warnings
    return r


def compose(conn, target: dict, step: int, profile: dict, days: int = 7, last: bool = False) -> tuple[int, dict]:
    """Crée un brouillon relu pour la cible. Retourne (id du message, relecture)."""
    history = sent_history(conn, target["id"])
    draft = complete_json(draft_prompt(profile, target, step, history, days, last), DRAFT_SCHEMA, "draft")
    first_subject = history[0]["subject"] if history else ""

    for i in range(MAX_REVIEWS):
        if step > 0:  # même fil : objet imposé
            draft["subject"] = "Re: " + first_subject.removeprefix("Re: ")
        rev = review(profile, target, draft["subject"], draft["body"], step, history)
        if passes(rev) or i == MAX_REVIEWS - 1:
            break
        draft = {"subject": rev["rewrite_subject"] or draft["subject"], "body": rev["rewrite_body"]}

    msg_id = db.save_message(conn, target["id"], step, draft, rev)
    db.log(conn, target["id"], "drafted", f"étape {step}, note {rev.get('score')}/10")
    return msg_id, rev
