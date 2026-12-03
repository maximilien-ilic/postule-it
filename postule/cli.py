"""postule <commande>  —  voir README.md"""
import argparse
import json
import shutil
import sys
import threading

from .config import ROOT, load_profile, settings


def cmd_init(_):
    for src, dst in ((".env.example", ".env"), ("profile.example.yaml", "profile.yaml")):
        if not (ROOT / dst).exists():
            shutil.copy(ROOT / src, ROOT / dst)
            print(f"créé {dst} : à remplir")
    from . import db
    db.connect()
    print(f"base : {settings.db_path}")


def cmd_import(a):
    from pathlib import Path
    from .sources import import_csv
    if not Path(a.csv).exists():
        sys.exit(f"Fichier introuvable : {a.csv}\nCrée-le à partir du modèle : cp targets.example.csv {a.csv}")
    added, skipped = import_csv(a.csv)
    print(f"{added} cibles ajoutées, {skipped} doublons ignorés")


def cmd_ft(a):
    from .sources import france_travail
    added, skipped = france_travail(a.keywords, a.departement, a.limit)
    print(f"France Travail : {added} offres ajoutées, {skipped} doublons")


def cmd_review(a):
    """Passe n'importe quel mail (fichier texte, 1re ligne = objet) à l'agent honnête."""
    from .compose import review
    text = open(a.file, encoding="utf-8").read() if a.file != "-" else sys.stdin.read()
    subject, _, body = text.partition("\n")
    target = {"kind": a.kind, "company": a.company, "contact_email": "x@y.z", "hook": a.hook,
              "description": a.context}
    rev = review(load_profile(), target, subject.removeprefix("Objet :").strip(), body.strip(), a.step, [])
    if a.json:
        print(json.dumps(rev, ensure_ascii=False, indent=2))
        return
    print(f"\nNOTE : {rev['score']}/10  ({rev['verdict']})\n\n{rev['first_impression']}\n")
    for title, key in (("Faits inventés", "invented_facts"), ("Ça sent l'IA", "ai_tells"), ("Clichés", "cliches"),
                       ("Alertes auto", "lint")):
        if rev.get(key):
            print(title + " :\n  - " + "\n  - ".join(rev[key]) + "\n")
    for p in rev["problems"]:
        print(f"« {p['quote']} »\n  problème : {p['issue']}\n  correction : {p['fix']}\n")
    print("--- RÉÉCRITURE ---\nObjet : " + rev["rewrite_subject"] + "\n\n" + rev["rewrite_body"])


def cmd_tick(_):
    from .engine import tick
    tick()


def cmd_board(_):
    import uvicorn
    from .board import app
    uvicorn.run(app, host="127.0.0.1", port=settings.board_port, log_level="warning")


def cmd_run(a):
    """Board + moteur dans le même process."""
    from .engine import run_forever
    p = load_profile()
    if p.get("name", "").strip() in ("", "Prénom Nom"):
        sys.exit("profile.yaml n'est pas encore rempli (name = « Prénom Nom »). Remplis-le avant de lancer.")
    if not (settings.mail_user and settings.mail_password) or settings.mail_user.startswith("ton.adresse"):
        sys.exit(".env n'est pas encore rempli (MAIL_USER / MAIL_PASSWORD). Lance `postule test` après.")
    threading.Thread(target=cmd_board, args=(a,), daemon=True).start()
    print(f"board : http://localhost:{settings.board_port}")
    run_forever(a.interval)


def cmd_digest(_):
    from . import db
    from .engine import digest
    digest(db.connect())


def cmd_test(_):
    from .notify import discord
    ok = True
    if settings.discord_webhook:
        discord("postule-it est branché", "Les notifications arriveront ici.", "info")
        print("Discord : message de test envoyé")
    else:
        print("Discord : DISCORD_WEBHOOK_URL vide"); ok = False
    try:
        import imaplib
        with imaplib.IMAP4_SSL(settings.imap_host) as M:
            M.login(settings.mail_user, settings.mail_password)
        print("IMAP : connexion OK")
        import smtplib
        import ssl
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=ssl.create_default_context()) as s:
            s.login(settings.mail_user, settings.mail_password)
        print("SMTP : connexion OK")
    except Exception as e:  # noqa: BLE001
        print(f"Mail : échec ({e})"); ok = False
    p = load_profile()
    if p.get("cv_path") and not (ROOT / p["cv_path"]).exists():
        print(f"CV introuvable : {p['cv_path']}"); ok = False
    sys.exit(0 if ok else 1)


def cmd_send_test(a):
    """Rédige (ou reprend) le vrai mail d'une cible et te l'envoie À TOI, pas à l'entreprise."""
    from . import db, mailer
    from .compose import compose
    from .engine import _route_draft
    from .notify import discord
    profile, conn = load_profile(), db.connect()
    t = conn.execute("SELECT * FROM targets WHERE id=?", (a.target,)).fetchone()
    if not t:
        sys.exit(f"cible {a.target} introuvable (ids visibles dans le board)")
    t = dict(t)
    m = conn.execute("SELECT * FROM messages WHERE target_id=? AND step=0 AND status IN ('draft','approved') "
                     "ORDER BY id DESC LIMIT 1", (t["id"],)).fetchone()
    if not m:
        print(f"Rédaction + relecture pour {t['company']}… (~1-2 min)")
        mid, rev = compose(conn, t, 0, profile)
        _route_draft(conn, t, mid, rev, step=0)
        conn.commit()
        m = conn.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
    rev = json.loads(m["review"] or "{}")
    print(f"\nNote du relecteur : {m['score']}/10 — {rev.get('first_impression', '')}\n")
    print(f"Objet : {m['subject']}\n\n{m['body']}\n")
    if t["kind"] == "person" and not t["contact_email"]:
        print(f"(message LinkedIn : {len(m['body'])} caractères, pas d'envoi par mail)")
        return
    msg = mailer.build(profile, settings.mail_user, f"[TEST {t['company']}] {m['subject']}", m["body"], 0, [])
    mailer.send(msg)
    discord(f"🧪 Test : mail pour {t['company']} envoyé sur ta boîte", m["subject"], "sent",
            {"Note": f"{m['score']}/10", "Destinataire réel": t["contact_email"] or "site"})
    print(f"Envoyé à {settings.mail_user} (l'entreprise n'a rien reçu). Le vrai mail attend ta validation.")


def main():
    p = argparse.ArgumentParser(prog="postule")
    sub = p.add_subparsers(required=True)
    sub.add_parser("init", help="crée .env, profile.yaml et la base").set_defaults(f=cmd_init)
    s = sub.add_parser("import", help="importe un CSV de cibles"); s.add_argument("csv"); s.set_defaults(f=cmd_import)
    s = sub.add_parser("france-travail", help="importe des offres via l'API France Travail")
    s.add_argument("keywords"); s.add_argument("--departement", default=""); s.add_argument("--limit", type=int, default=50)
    s.set_defaults(f=cmd_ft)
    s = sub.add_parser("review", help="fait juger un mail par l'agent honnête")
    s.add_argument("file", help="fichier texte (1re ligne = objet) ou - pour stdin")
    s.add_argument("--company", default="(inconnue)"); s.add_argument("--hook", default="")
    s.add_argument("--context", default="", help="texte de l'offre ou infos entreprise")
    s.add_argument("--kind", default="spontaneous", choices=["offer", "spontaneous"])
    s.add_argument("--step", type=int, default=0); s.add_argument("--json", action="store_true")
    s.set_defaults(f=cmd_review)
    sub.add_parser("tick", help="un seul passage du moteur").set_defaults(f=cmd_tick)
    sub.add_parser("board", help="board seul").set_defaults(f=cmd_board)
    s = sub.add_parser("run", help="board + moteur en continu"); s.add_argument("--interval", type=int, default=60)
    s.set_defaults(f=cmd_run)
    sub.add_parser("digest", help="envoie le point du jour sur Discord").set_defaults(f=cmd_digest)
    sub.add_parser("test", help="vérifie Discord, SMTP, IMAP, CV").set_defaults(f=cmd_test)
    s = sub.add_parser("send-test", help="t'envoie à toi le vrai mail prévu pour une cible")
    s.add_argument("target", type=int, help="id de la cible"); s.set_defaults(f=cmd_send_test)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
