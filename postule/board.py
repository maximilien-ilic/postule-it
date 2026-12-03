"""Board de suivi : http://localhost:8765"""
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import db
from .compose import is_linkedin, passes, review, sent_history
from .config import load_profile
from .engine import stats
from .prompts import lint

app = FastAPI(title="postule-it")
HTML = Path(__file__).parent / "static" / "board.html"


class NewTarget(BaseModel):
    company: str
    contact_name: str = ""
    contact_email: str = ""
    contact_role: str = ""
    linkedin_url: str = ""
    title: str = ""
    url: str = ""
    description: str = ""
    hook: str = ""
    location: str = ""
    kind: str | None = None


class EditMessage(BaseModel):
    subject: str
    body: str


class Status(BaseModel):
    status: str


class EditTarget(BaseModel):
    contact_name: str | None = None
    contact_email: str | None = None
    contact_role: str | None = None
    linkedin_url: str | None = None
    hook: str | None = None


def _msg(conn, mid):
    m = conn.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
    if not m:
        raise HTTPException(404)
    return dict(m)


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML.read_text(encoding="utf-8")


@app.get("/api/targets")
def targets():
    conn = db.connect()
    rows = conn.execute("""
        SELECT t.*, (SELECT score FROM messages m WHERE m.target_id=t.id ORDER BY id DESC LIMIT 1) AS score,
               (SELECT count(*) FROM messages m WHERE m.target_id=t.id AND m.status='sent') AS n_sent,
               (SELECT count(*) FROM messages m WHERE m.target_id=t.id AND m.status='draft') AS n_draft,
               (SELECT max(sent_at) FROM messages m WHERE m.target_id=t.id) AS last_sent
        FROM targets t WHERE t.status != 'archived' ORDER BY t.updated_at DESC""").fetchall()
    return {"targets": [dict(r) for r in rows], "statuses": db.STATUSES, "stats": stats(conn)}


@app.get("/api/targets/{tid}")
def target(tid: int):
    conn = db.connect()
    t = conn.execute("SELECT * FROM targets WHERE id=?", (tid,)).fetchone()
    if not t:
        raise HTTPException(404)
    msgs = [dict(m) | {"review": json.loads(m["review"] or "{}")}
            for m in conn.execute("SELECT * FROM messages WHERE target_id=? ORDER BY id", (tid,))]
    for m in msgs:
        m["lint"] = lint(m["subject"], m["body"], m["step"], linkedin=is_linkedin(dict(t)))
    return {
        "target": dict(t),
        "messages": msgs,
        "replies": [dict(r) for r in conn.execute("SELECT * FROM replies WHERE target_id=? ORDER BY id", (tid,))],
        "events": [dict(e) for e in conn.execute("SELECT * FROM events WHERE target_id=? ORDER BY id DESC", (tid,))],
    }


@app.post("/api/targets")
def add(t: NewTarget):
    conn = db.connect()
    data = t.model_dump()
    if not data.get("kind"):
        data.pop("kind")
    tid = db.add_target(conn, **data, source="board")
    conn.commit()
    if not tid:
        raise HTTPException(409, "Déjà présent")
    return {"id": tid}


@app.patch("/api/targets/{tid}")
def edit_target(tid: int, e: EditTarget):
    conn = db.connect()
    for k, v in e.model_dump(exclude_none=True).items():
        conn.execute(f"UPDATE targets SET {k}=?, updated_at=? WHERE id=?", (v.strip(), db.now(), tid))
    db.log(conn, tid, "edited", ", ".join(e.model_dump(exclude_none=True)))
    conn.commit()
    return {"ok": True}


@app.post("/api/targets/{tid}/status")
def set_status(tid: int, s: Status):
    if s.status not in db.STATUSES:
        raise HTTPException(400, "statut inconnu")
    conn = db.connect()
    db.set_status(conn, tid, s.status, "manuel (board)")
    conn.commit()
    return {"ok": True}


@app.post("/api/targets/{tid}/regenerate")
def regenerate(tid: int):
    """Jette les brouillons et repasse la cible en 'new' : le moteur réécrit au prochain tick."""
    conn = db.connect()
    conn.execute("UPDATE messages SET status='skipped' WHERE target_id=? AND status IN ('draft','approved')", (tid,))
    if not sent_history(conn, tid):
        db.set_status(conn, tid, "new", "régénération demandée")
    conn.execute("DELETE FROM events WHERE target_id=? AND type='error'", (tid,))
    conn.commit()
    return {"ok": True}


@app.post("/api/targets/{tid}/applied")
def applied(tid: int):
    """Candidature faite à la main sur le site : on date l'envoi pour programmer le rappel J+7."""
    conn = db.connect()
    m = conn.execute("SELECT id FROM messages WHERE target_id=? AND step=0 ORDER BY id DESC LIMIT 1",
                     (tid,)).fetchone()
    if m:
        conn.execute("UPDATE messages SET status='sent', sent_at=? WHERE id=?", (db.now(), m["id"]))
    db.set_status(conn, tid, "sent", "postulé sur le site")
    conn.commit()
    return {"ok": True}


@app.put("/api/messages/{mid}")
def edit(mid: int, e: EditMessage):
    conn = db.connect()
    m = _msg(conn, mid)
    if m["status"] == "sent":
        raise HTTPException(400, "déjà envoyé")
    conn.execute("UPDATE messages SET subject=?, body=? WHERE id=?", (e.subject, e.body, mid))
    db.log(conn, m["target_id"], "edited", f"message {mid}")
    conn.commit()
    t = dict(conn.execute("SELECT * FROM targets WHERE id=?", (m["target_id"],)).fetchone())
    return {"lint": lint(e.subject, e.body, m["step"], linkedin=is_linkedin(t))}


@app.post("/api/messages/{mid}/approve")
def approve(mid: int):
    conn = db.connect()
    m = _msg(conn, mid)
    t = conn.execute("SELECT * FROM targets WHERE id=?", (m["target_id"],)).fetchone()
    if not t["contact_email"]:
        raise HTTPException(400, "Pas d'email de contact : ajoute-le ou postule sur le site")
    conn.execute("UPDATE messages SET status='approved' WHERE id=?", (mid,))
    if m["step"] == 0:
        db.set_status(conn, m["target_id"], "queued", "validé dans le board")
    else:
        db.log(conn, m["target_id"], "approved", f"relance {m['step']}")
    conn.commit()
    return {"ok": True}


@app.post("/api/messages/{mid}/review")
def rereview(mid: int):
    """Relance l'agent honnête sur le texte actuel (après tes modifs). ~30-60 s."""
    conn = db.connect()
    m = _msg(conn, mid)
    t = dict(conn.execute("SELECT * FROM targets WHERE id=?", (m["target_id"],)).fetchone())
    rev = review(load_profile(), t, m["subject"], m["body"], m["step"], sent_history(conn, t["id"]))
    conn.execute("UPDATE messages SET score=?, review=? WHERE id=?",
                 (rev["score"], json.dumps(rev, ensure_ascii=False), mid))
    db.log(conn, t["id"], "reviewed", f"note {rev['score']}/10")
    conn.commit()
    return {"review": rev, "passes": passes(rev)}


@app.post("/api/messages/{mid}/use_rewrite")
def use_rewrite(mid: int):
    conn = db.connect()
    m = _msg(conn, mid)
    rev = json.loads(m["review"] or "{}")
    if not rev.get("rewrite_body"):
        raise HTTPException(400, "pas de réécriture")
    subject = m["subject"] if m["step"] else (rev.get("rewrite_subject") or m["subject"])
    conn.execute("UPDATE messages SET subject=?, body=? WHERE id=?", (subject, rev["rewrite_body"], mid))
    conn.commit()
    return {"ok": True}
