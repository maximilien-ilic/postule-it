"""Lecture IMAP : détecte les réponses, les classe, arrête les relances, notifie."""
import email
import imaplib
import re
from datetime import datetime, timedelta
from email.header import decode_header, make_header
from email.utils import parseaddr

from . import db
from .config import settings
from .llm import LLMError, complete_json
from .notify import board_url, discord
from .prompts import REPLY_SCHEMA, reply_prompt

FREE_DOMAINS = {"gmail.com", "outlook.com", "hotmail.com", "hotmail.fr", "yahoo.fr", "yahoo.com",
                "live.fr", "orange.fr", "free.fr", "icloud.com", "laposte.net", "wanadoo.fr"}
AUTO_RE = re.compile(r"absen|out of office|automatic reply|réponse automatique|accusé de réception|"
                     r"auto-?reply|congés|vacation", re.I)
STATUS_FOR = {"interview": "interview", "positive": "replied", "other": "replied", "rejection": "rejected"}


def _dec(v) -> str:
    return str(make_header(decode_header(v))) if v else ""


def _text(msg) -> str:
    for part in msg.walk() if msg.is_multipart() else [msg]:
        if part.get_content_type() == "text/plain" and not part.get_filename():
            return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
    for part in msg.walk() if msg.is_multipart() else [msg]:
        if part.get_content_type() == "text/html":
            html = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
            return re.sub(r"<[^>]+>", " ", html)
    return ""


def _match(conn, sender: str, refs: str, raw_text: str = "") -> int | None:
    ids = re.findall(r"<[^>]+>", refs)
    if ids:
        q = ",".join("?" * len(ids))
        row = conn.execute(f"SELECT target_id FROM messages WHERE message_id IN ({q})", ids).fetchone()
        if row:
            return row[0]
    addr = sender.lower()
    row = conn.execute(
        "SELECT id FROM targets WHERE lower(contact_email)=? AND status NOT IN ('new','to_review')", (addr,)
    ).fetchone()
    if row:
        return row[0]
    domain = addr.split("@")[-1]
    if domain and domain not in FREE_DOMAINS:
        row = conn.execute(
            "SELECT id FROM targets WHERE lower(contact_email) LIKE ? AND status IN ('sent','followed_up') "
            "ORDER BY updated_at DESC", (f"%@{domain}",)
        ).fetchone()
        if row:
            return row[0]
    return None


def poll(profile: dict) -> int:
    """Retourne le nombre de nouvelles réponses rattachées à une candidature."""
    if not (settings.mail_user and settings.mail_password):
        return 0
    conn = db.connect()
    first = conn.execute("SELECT min(sent_at) FROM messages WHERE status='sent'").fetchone()[0]
    if not first:
        return 0
    since = (datetime.fromisoformat(first) - timedelta(days=1)).strftime("%d-%b-%Y")
    found = 0
    with imaplib.IMAP4_SSL(settings.imap_host) as M:
        M.login(settings.mail_user, settings.mail_password)
        M.select("INBOX", readonly=True)
        _, data = M.uid("search", None, f'(SINCE "{since}")')
        known = {r[0] for r in conn.execute("SELECT uid FROM replies")}
        for uid in (u.decode() for u in data[0].split()):
            if uid in known:
                continue
            _, h = M.uid("fetch", uid, "(BODY.PEEK[HEADER])")
            head = email.message_from_bytes(h[0][1])
            sender = parseaddr(head.get("From", ""))[1].lower()
            if sender == settings.mail_user.lower():
                continue
            subject = _dec(head.get("Subject"))
            refs = f"{head.get('In-Reply-To', '')} {head.get('References', '')}"
            bounce = sender.startswith(("mailer-daemon", "postmaster"))
            target_id = None if bounce else _match(conn, sender, refs)
            if bounce or target_id:
                _, b = M.uid("fetch", uid, "(BODY.PEEK[])")
                full = email.message_from_bytes(b[0][1])
                text = _text(full)
                if bounce:
                    target_id = _match_bounce(conn, b[0][1].decode("utf-8", "replace"))
            if not target_id:
                conn.execute("INSERT OR IGNORE INTO replies(uid, sender, subject, category, received_at) "
                             "VALUES (?,?,?,?,?)", (uid, sender, subject, "unmatched", db.now()))
                conn.commit()
                continue
            _handle(conn, uid, target_id, sender, subject, text, head, bounce)
            found += 1
    return found


def _match_bounce(conn, raw: str) -> int | None:
    for mid in re.findall(r"<[^>\s]+@[^>\s]+>", raw):
        row = conn.execute("SELECT target_id FROM messages WHERE message_id=?", (mid,)).fetchone()
        if row:
            return row[0]
    return None


def _handle(conn, uid, target_id, sender, subject, text, head, bounce):
    t = dict(conn.execute("SELECT * FROM targets WHERE id=?", (target_id,)).fetchone())
    summary = ""
    if bounce:
        category = "bounce"
    elif head.get("Auto-Submitted", "no").lower() != "no" or AUTO_RE.search(subject):
        category = "auto_reply"
    else:
        try:
            r = complete_json(reply_prompt(sender, subject, text), REPLY_SCHEMA, "reply")
            category, summary = r["category"], r["summary"]
        except LLMError:
            category = "other"
    snippet = re.sub(r"\s+", " ", text).strip()[:600]
    conn.execute("INSERT OR IGNORE INTO replies(target_id, uid, sender, subject, snippet, category, received_at) "
                 "VALUES (?,?,?,?,?,?,?)", (target_id, uid, sender, subject, summary or snippet, category, db.now()))
    db.log(conn, target_id, f"reply:{category}", summary or subject)

    if category == "bounce":
        db.set_status(conn, target_id, "archived", "adresse invalide (bounce)")
        discord(f"Adresse invalide : {t['company']}", f"{t['contact_email']} n'existe pas. "
                "Trouve un autre contact puis remets la carte en « new ».", "error", url=board_url(target_id))
    elif category == "auto_reply":
        discord(f"Réponse auto de {t['company']}", subject, "info")  # les relances continuent
    else:
        db.set_status(conn, target_id, STATUS_FOR[category], summary)
        title = {"interview": "🎯 Entretien proposé", "rejection": "Refus", "positive": "Réponse positive",
                 "other": "Nouvelle réponse"}[category]
        discord(f"{title} : {t['company']}", summary or snippet[:300],
                {"interview": "interview", "rejection": "rejection"}.get(category, "reply"),
                {"De": sender, "Objet": subject}, url=board_url(target_id))
    conn.commit()
