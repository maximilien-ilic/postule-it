"""Sources de cibles : CSV (LinkedIn, WTTJ, Indeed, JobTeaser... copiés à la main) et API France Travail.

Pas de scraping ni de remplissage automatique de formulaires sur LinkedIn / Indeed / WTTJ :
c'est interdit par leurs CGU et ça fait bannir le compte. Pour ces offres, l'outil prépare le
texte et tu cliques « Postuler » toi-même (2 minutes par offre).
"""
import csv
import re
from pathlib import Path

import httpx

from . import db
from .config import settings

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
CSV_COLUMNS = ["company", "contact_name", "contact_email", "contact_role", "linkedin_url", "title", "url",
               "description", "hook", "location", "kind"]


def import_csv(path: str) -> tuple[int, int]:
    conn = db.connect()
    added = skipped = 0
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            row = {k.strip(): (v or "").strip() for k, v in row.items() if k}
            if not row.get("company"):
                continue
            if row.get("contact_email") and not EMAIL_RE.fullmatch(row["contact_email"]):
                row["contact_email"] = ""
            if not row.get("kind"):
                row.pop("kind", None)
            ok = db.add_target(conn, **row, source=f"csv:{Path(path).name}")
            added += bool(ok)
            skipped += not ok
    conn.commit()
    return added, skipped


def france_travail(keywords: str, departement: str = "", limit: int = 50) -> tuple[int, int]:
    if not (settings.ft_client_id and settings.ft_client_secret):
        raise SystemExit("FT_CLIENT_ID / FT_CLIENT_SECRET manquants (crée une appli sur francetravail.io)")
    tok = httpx.post(
        "https://entreprise.francetravail.fr/connexion/oauth2/access_token",
        params={"realm": "/partenaire"},
        data={"grant_type": "client_credentials", "client_id": settings.ft_client_id,
              "client_secret": settings.ft_client_secret, "scope": settings.ft_scope},
        timeout=20,
    )
    tok.raise_for_status()
    params = {"motsCles": keywords, "range": f"0-{min(limit, 150) - 1}"}
    if departement:
        params["departement"] = departement
    r = httpx.get("https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search",
                  params=params, headers={"Authorization": f"Bearer {tok.json()['access_token']}"},
                  timeout=30)
    if r.status_code == 204:
        return 0, 0
    r.raise_for_status()
    conn = db.connect()
    added = skipped = 0
    for o in r.json().get("resultats", []):
        contact = o.get("contact") or {}
        mail = EMAIL_RE.search(contact.get("courriel", "") or "")
        ok = db.add_target(
            conn, kind="offer",
            company=(o.get("entreprise") or {}).get("nom") or "Entreprise (France Travail)",
            contact_name=contact.get("nom", ""),
            contact_email=mail.group(0) if mail else "",
            title=o.get("intitule", ""),
            url=(o.get("origineOffre") or {}).get("urlOrigine", "")
                or f"https://candidat.francetravail.fr/offres/recherche/detail/{o.get('id')}",
            description=o.get("description", ""),
            location=(o.get("lieuTravail") or {}).get("libelle", ""),
            source="france_travail",
        )
        added += bool(ok)
        skipped += not ok
    conn.commit()
    return added, skipped
