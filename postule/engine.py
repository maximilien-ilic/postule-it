"""Boucle principale : rédige, envoie (avec limites), programme les relances J+N, lit les réponses."""
import random
import time
import traceback
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import db, inbox, mailer
from .compose import compose, passes, sent_history
from .config import load_profile, settings
from .llm import LLMError
from .notify import board_url, discord

DRAFTS_PER_TICK = 2
INBOX_EVERY = timedelta(minutes=5)
_last_poll = datetime.min.replace(tzinfo=timezone.utc)


def _now():
    return datetime.now(timezone.utc)


def in_send_window(when: datetime | None = None) -> bool:
    local = (when or _now()).astimezone(ZoneInfo(settings.timezone))
    return local.weekday() < 5 and any(a <= local.hour < b for a, b in settings.send_hours)


# ------------------------------------------------------------------ rédaction

def draft_new(conn, profile) -> None:
    rows = conn.execute("SELECT * FROM targets WHERE status='new' ORDER BY id LIMIT ?", (DRAFTS_PER_TICK,))
    for t in [dict(r) for r in rows]:
        errors = conn.execute("SELECT count(*) FROM events WHERE target_id=? AND type='error'",
                              (t["id"],)).fetchone()[0]
        if errors >= 3:
            continue
        try:
            msg_id, rev = compose(conn, t, 0, profile)
        except (LLMError, Exception) as e:  # noqa: BLE001 - on log et on continue avec les autres
            db.log(conn, t["id"], "error", str(e)[:500])
            conn.commit()
            continue
        _route_draft(conn, t, msg_id, rev, step=0)
        conn.commit()


def _route_draft(conn, t, msg_id, rev, step):
    """Valide automatiquement si AUTO_SEND et bonne note, sinon attend ta validation."""
    if not t["contact_email"] and t["kind"] == "person":
        db.set_status(conn, t["id"], "manual", "message LinkedIn à envoyer")
        discord(f"Message LinkedIn prêt : {t['contact_name']} ({t['company']})",
                f"{t['contact_role']}\nNote {rev.get('score')}/10. Copie-le depuis le board et envoie l'invitation.",
                "action", url=t["linkedin_url"] or board_url(t["id"]))
    elif not t["contact_email"]:
        db.set_status(conn, t["id"], "manual", "pas d'email : postuler sur le site")
        discord(f"À postuler sur le site : {t['company']}",
                f"{t['title']}\nLettre prête (note {rev.get('score')}/10). Copie-la depuis le board.",
                "action", url=t["url"] or board_url(t["id"]))
    elif settings.auto_send and passes(rev):
        conn.execute("UPDATE messages SET status='approved' WHERE id=?", (msg_id,))
        if step == 0:
            db.set_status(conn, t["id"], "queued", f"auto-validé {rev.get('score')}/10")
    else:
        if step == 0:
            db.set_status(conn, t["id"], "to_review", f"note {rev.get('score')}/10")
        discord(f"À valider : {t['company']}" + (f" (relance {step})" if step else ""),
                rev.get("first_impression", ""), "action",
                {"Note": f"{rev.get('score')}/10", "Inventions": len(rev.get("invented_facts", []))},
                url=board_url(t["id"]))


# ------------------------------------------------------------------ relances

def schedule_followups(conn, profile) -> None:
    rows = conn.execute("SELECT * FROM targets WHERE status IN ('sent','followed_up')").fetchall()
    days = settings.followup_days
    for t in [dict(r) for r in rows]:
        hist = sent_history(conn, t["id"])
        if not hist:
            continue
        n = len(hist)  # prochaine étape
        last_sent = datetime.fromisoformat(hist[-1]["sent_at"])
        pending = conn.execute("SELECT 1 FROM messages WHERE target_id=? AND step=? AND status IN "
                               "('draft','approved')", (t["id"], n)).fetchone()
        if pending:
            continue
        if n - 1 >= len(days):  # toutes les relances faites
            if _now() - last_sent >= timedelta(days=7):
                db.set_status(conn, t["id"], "no_response", "aucune réponse après relances")
                conn.commit()
            continue
        wait = days[n - 1] - (days[n - 2] if n >= 2 else 0)
        if _now() - last_sent < timedelta(days=wait):
            continue
        if not t["contact_email"]:  # candidature via site : simple rappel
            if not conn.execute("SELECT 1 FROM events WHERE target_id=? AND type=?",
                                (t["id"], f"reminder:{n}")).fetchone():
                db.log(conn, t["id"], f"reminder:{n}")
                discord(f"Relance manuelle : {t['contact_name'] or t['company']}",
                        f"Envoyé il y a {wait} jours sans réponse. Relance par un message court "
                        "(LinkedIn ou site), ou ajoute un email dans le board pour une relance auto.",
                        "action", url=t["linkedin_url"] or board_url(t["id"]))
                conn.commit()
            continue
        try:
            msg_id, rev = compose(conn, t, n, profile, days=wait, last=(n == len(days) and len(days) > 1))
        except Exception as e:  # noqa: BLE001
            db.log(conn, t["id"], "error", f"relance : {str(e)[:400]}")
            conn.commit()
            continue
        _route_draft(conn, t, msg_id, rev, step=n)
        conn.commit()


# ------------------------------------------------------------------ envoi

def send_next(conn, profile) -> bool:
    if not in_send_window():
        return False
    today = _now().astimezone(ZoneInfo(settings.timezone)).date()
    sent_today = sum(
        1 for (s,) in conn.execute("SELECT sent_at FROM messages WHERE status='sent' AND message_id != ''")
        if datetime.fromisoformat(s).astimezone(ZoneInfo(settings.timezone)).date() == today
    )
    if sent_today >= settings.daily_limit:
        return False
    last = conn.execute("SELECT id, sent_at FROM messages WHERE status='sent' AND message_id != '' "
                        "ORDER BY sent_at DESC LIMIT 1").fetchone()
    if last:
        gap = random.Random(last["id"]).randint(*settings.send_gap)
        if _now() - datetime.fromisoformat(last["sent_at"]) < timedelta(minutes=gap):
            return False
    m = conn.execute(
        "SELECT m.*, t.contact_email, t.company FROM messages m JOIN targets t ON t.id=m.target_id "
        "WHERE m.status='approved' AND t.contact_email != '' "
        "AND t.status IN ('queued','sent','followed_up') ORDER BY m.step DESC, m.id LIMIT 1"
    ).fetchone()
    if not m:
        return False
    hist = sent_history(conn, m["target_id"])
    try:
        msg = mailer.build(profile, m["contact_email"], m["subject"], m["body"], m["step"],
                           [h["message_id"] for h in hist if h["message_id"]])
        mid = mailer.send(msg)
    except Exception as e:  # noqa: BLE001
        conn.execute("UPDATE messages SET status='failed', error=? WHERE id=?", (str(e)[:500], m["id"]))
        db.log(conn, m["target_id"], "error", f"envoi : {e}")
        conn.commit()
        discord(f"Échec d'envoi : {m['company']}", str(e)[:500], "error", url=board_url(m["target_id"]))
        return False
    conn.execute("UPDATE messages SET status='sent', message_id=?, sent_at=? WHERE id=?",
                 (mid, db.now(), m["id"]))
    db.set_status(conn, m["target_id"], "sent" if m["step"] == 0 else "followed_up", f"étape {m['step']}")
    conn.commit()
    label = "Candidature envoyée" if m["step"] == 0 else f"Relance {m['step']} envoyée"
    discord(f"{label} : {m['company']}", m["subject"], "sent",
            {"À": m["contact_email"], "Aujourd'hui": f"{sent_today + 1}/{settings.daily_limit}"},
            url=board_url(m["target_id"]))
    return True


# ------------------------------------------------------------------ digest

def stats(conn) -> dict:
    by = dict(conn.execute("SELECT status, count(*) FROM targets GROUP BY status").fetchall())
    sent = conn.execute("SELECT count(DISTINCT target_id) FROM messages WHERE status='sent'").fetchone()[0]
    answered = sum(by.get(s, 0) for s in ("replied", "interview", "rejected"))
    return {"by_status": by, "contacted": sent, "answered": answered,
            "reply_rate": round(100 * answered / sent) if sent else 0}


def digest(conn) -> None:
    s = stats(conn)
    b = s["by_status"]
    discord("📊 Point du jour",
            f"{s['contacted']} entreprises contactées, {s['answered']} réponses ({s['reply_rate']} %).",
            "info", {"À valider": b.get("to_review", 0), "À postuler (site)": b.get("manual", 0),
                     "En attente": b.get("sent", 0) + b.get("followed_up", 0),
                     "Entretiens": b.get("interview", 0), "Refus": b.get("rejected", 0)},
            url=board_url())
    db.log(conn, None, "digest", _now().date().isoformat())
    conn.commit()


def _digest_due(conn) -> bool:
    local = _now().astimezone(ZoneInfo(settings.timezone))
    if local.hour < 18:
        return False
    return not conn.execute("SELECT 1 FROM events WHERE type='digest' AND detail=?",
                            (_now().date().isoformat(),)).fetchone()


# ------------------------------------------------------------------ boucle

def tick(profile=None) -> None:
    global _last_poll
    profile = profile or load_profile()
    conn = db.connect()
    try:
        if _now() - _last_poll >= INBOX_EVERY:
            _last_poll = _now()
            try:
                inbox.poll(profile)
            except Exception as e:  # noqa: BLE001
                db.log(conn, None, "error", f"imap : {e}")
                conn.commit()
        draft_new(conn, profile)
        schedule_followups(conn, profile)
        send_next(conn, profile)
        if _digest_due(conn):
            digest(conn)
    finally:
        conn.close()


def run_forever(interval: int = 60) -> None:
    print(f"postule-it tourne (tick toutes les {interval}s). Ctrl+C pour arrêter.")
    while True:
        try:
            tick()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        time.sleep(interval)
