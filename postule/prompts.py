"""Prompts du rédacteur, du relecteur honnête et du classifieur de réponses.

Les règles viennent de docs/guide-mails.md (synthèse de la recherche, avec sources).
"""
import json
import re

# ---------------------------------------------------------------- règles communes

RULES = """\
RÈGLES D'UN BON MAIL DE CANDIDATURE (stage informatique, France) :
1. Objet clair et cherchable : type de candidature + poste + durée + date de début + nom.
   Ex : "Candidature stage développeur backend (6 mois, janvier 2027) – Prénom Nom".
   Pour une offre, reprendre l'intitulé exact et la référence si elle existe.
2. Court : 80 à 150 mots pour un premier mail, 40 à 70 mots pour une relance. 3 paragraphes courts max.
3. Première phrase = qui, quoi, quand. Pas de préambule, pas de "Je me permets de vous contacter".
4. UNE raison précise et vérifiable de viser CETTE entreprise (le "hook" fourni). Si aucun hook n'est
   fourni, rester sobre plutôt qu'inventer un compliment générique.
5. UNE preuve concrète : un projet avec ce qu'il fait et un résultat ou un lien. Pas une liste de compétences.
6. Une demande simple et facile : un échange de 15 minutes, ou le nom de la bonne personne.
7. Format du stage dès la première ou deuxième phrase, tel qu'il est dans le PROFIL (internship) :
   type (stage alterné), durée, rythme (ex : 3 semaines en entreprise / 1 semaine à l'école), date de
   début. C'est une info décisive pour l'entreprise : ne jamais l'omettre ni la déformer.
8. Mentionner le CV en pièce jointe. Pas de lettre de motivation recopiée dans le mail.
9. Vouvoiement. "Bonjour Madame X," / "Bonjour Monsieur X," si le nom est connu, sinon "Bonjour,".
   Formule de fin simple : "Bonne journée," ou "Cordialement,". Pas de "Je vous prie d'agréer...".
10. Ne JAMAIS inventer : chaque fait sur le candidat doit venir du PROFIL, chaque fait sur l'entreprise
   doit venir de l'OFFRE / du HOOK / de la DESCRIPTION. Pas de chiffres inventés.
11. Écrire comme un étudiant réel qui écrit vite mais proprement : phrases de longueurs variées,
    mots simples, un peu de personnalité. Imiter l'EXEMPLE D'ÉCRITURE du candidat s'il est fourni.

À BANNIR (clichés et marqueurs typiques de texte généré) :
"je me permets", "dynamique et motivé", "passionné par", "rigoureux, curieux et autonome",
"n'hésitez pas", "dans l'attente de votre retour", "je vous prie d'agréer", "fort de",
"véritable", "au sein de votre prestigieuse", "relever de nouveaux défis", "plonger",
"synergie", "valeur ajoutée", "mettre à profit", "je suis convaincu que mon profil correspond
parfaitement", "c'est avec un grand intérêt", "votre entreprise innovante", "en constante évolution",
listes de trois adjectifs, tirets cadratins (—), emojis, gras, puces dans le corps du mail,
phrases qui commencent toutes par "Je".
"""

BANNED = [
    "je me permets", "dynamique et motivé", "passionné par", "passionnée par", "n'hésitez pas",
    "dans l'attente de votre retour", "je vous prie d'agréer", "fort de ", "forte de ", "véritable",
    "prestigieuse", "relever de nouveaux défis", "plonger", "synergie", "valeur ajoutée",
    "mettre à profit", "correspond parfaitement", "c'est avec un grand intérêt", "en constante évolution",
    "rigoureux", "curieux et autonome", "—",
]


def lint(subject: str, body: str, step: int, linkedin: bool = False) -> list[str]:
    """Contrôles déterministes, gratuits, montrés dans le board et donnés au relecteur."""
    warnings = []
    if linkedin:
        if len(body) > 300:
            warnings.append(f"Message LinkedIn trop long : {len(body)} caractères (max 300)")
        return warnings + [f"Formule à éviter : « {b.strip()} »" for b in BANNED if b in body.lower()]
    low = body.lower()
    for b in BANNED:
        if b in low:
            warnings.append(f"Formule à éviter : « {b.strip()} »")
    words = len(re.findall(r"\w+", body))
    lo, hi = (80, 160) if step == 0 else (30, 80)
    if not lo <= words <= hi:
        warnings.append(f"Longueur : {words} mots (cible {lo}-{hi})")
    starts = [s.strip().split(" ")[0].lower() for s in re.split(r"[.!?]\s+", body) if s.strip()]
    if starts and sum(w in ("je", "j'ai", "j'aimerais") or w.startswith("j'") for w in starts) / len(starts) > 0.5:
        warnings.append("Plus de la moitié des phrases commencent par « Je »")
    if step == 0 and len(subject) > 90:
        warnings.append("Objet trop long")
    if "{" in body or "[" in body:
        warnings.append("Placeholder oublié ({...} ou [...])")
    return warnings


# ---------------------------------------------------------------- rédacteur

# Version E, choisie par le candidat le 2026-12-03 (7/10 au relecteur). Sert de modèle de structure et de ton.
MODEL_EMAIL = """Objet : Candidature spontanée – Stage alterné développeur full stack (6 mois, dès janvier 2027) – Maximilien Ilic

Bonjour,

Étudiant en 3e année à l'IIM (Pôle Léonard de Vinci), je cherche un stage alterné de 6 mois (3 semaines en entreprise, 1 semaine à l'école), à partir de fin décembre 2026 ou début janvier 2027.

Cet été, en stage chez Holinea, j'ai développé une plateforme de mise en relation patients / thérapeutes et mené son audit de sécurité (XSS, CSRF, contrôle d'accès, RGPD), puis corrigé les failles. À côté, j'ai monté un pipeline GitHub Actions qui fait analyser chaque commit par l'API Claude et publie un rapport de sécurité dans la pull request. Ce que je veux apprendre chez Somone, avec la supervision managée, c'est la suite : surveiller une application une fois en production. J'ai d'autres projets sur github.com/maximilien-ilic et j'aimerais beaucoup en discuter avec vous.

Auriez-vous 15 minutes la semaine prochaine ? Mon CV est en pièce jointe.

Bonne journée,"""

MODEL_GUIDE = """MODÈLE VALIDÉ PAR LE CANDIDAT (écrit pour Somone). Reprends SA STRUCTURE et SON TON, pas ses phrases
mot pour mot, et adapte tout ce qui concerne l'entreprise :
- Objet : "Candidature spontanée – Stage alterné développeur full stack (6 mois, dès janvier 2027) – Maximilien Ilic"
  (pour une offre : remplacer par l'intitulé exact de l'offre).
- §1 (court) : école + stage alterné, durée, rythme, dates. Rien d'autre.
- §2 (le cœur) : 1 ou 2 preuves concrètes choisies pour coller à CETTE entreprise (Holinea, pipeline,
  CRUD-Security, EDS...), puis UNE phrase qui relie ce qu'elle fait (hook / description) à ce que le candidat
  veut apprendre ou apporter, puis la phrase sur les autres projets avec le lien GitHub et l'envie d'en discuter.
- §3 : demande de 15 minutes + CV en pièce jointe. Fin : "Bonne journée,".
Ne jamais écrire "Somone" ni "supervision managée" pour une autre entreprise.
--- MODÈLE ---
""" + MODEL_EMAIL + "\n--- FIN DU MODÈLE ---\n"


DRAFT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["subject", "body"],
    "properties": {
        "subject": {"type": "string"},
        "body": {"type": "string", "description": "Corps du mail, salutation incluse, SANS signature"},
    },
}

STEP_GOALS = {
    "offer": "Réponse à une offre publiée. Relier UNE exigence de l'offre à UNE preuve du profil.",
    "spontaneous": ("Candidature spontanée (pas d'offre). Expliquer en une phrase pourquoi cette entreprise "
                    "(hook), ce que le candidat peut faire concrètement, et demander un échange court "
                    "ou le contact de la bonne personne."),
    "person": ("Message LinkedIn (note d'invitation) à une personne précise : {who}. 300 caractères "
               "MAXIMUM espaces compris (limite LinkedIn), subject = \"\". Pas de salutation longue, pas de "
               "formule de fin, pas de pièce jointe. Une phrase sur pourquoi ELLE (son rôle, son équipe), le "
               "stage alterné en une demi-phrase, puis une question simple : peut-on échanger 10 minutes, ou "
               "à qui envoyer le CV. Vouvoiement."),
    "manual": ("Pas d'email : texte à coller dans le champ « message / motivation » du formulaire de "
               "candidature en ligne. 120-180 mots, pas de salutation par nom, subject = \"\"."),
    "followup": ("RELANCE n°{n} dans le même fil, {days} jours après le mail précédent, sans réponse. "
                 "40-70 mots. Ne pas répéter le premier mail ni écrire \"je vous relance\". Apporter UN "
                 "élément nouveau tiré du PROFIL (un autre projet, la date de début flexible, un lien) OU "
                 "une question précise et facile (\"Est-ce que l'équipe X prend des stagiaires en "
                 "janvier ?\"). Aucune culpabilisation (pas de \"je n'ai pas eu de retour\"). "
                 "Laisser une porte de sortie facile (\"si ce n'est pas le bon moment, un simple non "
                 "me va très bien\"). Subject = \"Re: \" + objet du premier mail."),
    "followup_last": ("DERNIÈRE relance, très courte (30-50 mots), polie, dire que c'est le dernier "
                      "message. Subject = \"Re: \" + objet du premier mail."),
}


def draft_prompt(profile: dict, target: dict, step: int, history: list[dict], days: int = 7,
                 last: bool = False, feedback: str = "") -> str:
    if step == 0 and target.get("kind") == "person" and not target.get("contact_email"):
        who = ", ".join(x for x in (target.get("contact_name"), target.get("contact_role"),
                                    target.get("company")) if x)
        goal = STEP_GOALS["person"].format(who=who)
    elif step == 0:
        goal = STEP_GOALS["manual" if not target.get("contact_email") else target["kind"]]
    else:
        goal = STEP_GOALS["followup_last" if last else "followup"].format(n=step, days=days)
    return f"""Tu écris un mail de candidature à la place d'un étudiant. Il sera relu par un recruteur
humain qui reçoit des dizaines de mails générés par IA par semaine et les repère en 3 secondes.

{RULES}
OBJECTIF DE CE MAIL : {goal}
{MODEL_GUIDE if step == 0 and target.get("contact_email") else ""}
PROFIL DU CANDIDAT (seule source autorisée de faits sur lui) :
{json.dumps(_profile_facts(profile), ensure_ascii=False, indent=1)}

EXEMPLE D'ÉCRITURE DU CANDIDAT (imite le rythme et le vocabulaire, pas le tutoiement) :
{profile.get("writing_sample", "").strip() or "(aucun)"}

CIBLE :
{json.dumps(_target_facts(target), ensure_ascii=False, indent=1)}

MAILS DÉJÀ ENVOYÉS DANS CE FIL :
{_history(history)}
{f"RETOURS DU RELECTEUR À CORRIGER ABSOLUMENT :{chr(10)}{feedback}{chr(10)}" if feedback else ""}
Réponds uniquement en JSON {{"subject": ..., "body": ...}}. Le body commence par la salutation et
se termine par la formule de politesse, SANS signature (elle est ajoutée automatiquement).
"""


# ---------------------------------------------------------------- relecteur honnête

REVIEW_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["score", "verdict", "first_impression", "ai_tells", "invented_facts", "cliches",
                 "problems", "rewrite_subject", "rewrite_body"],
    "properties": {
        "score": {"type": "integer", "description": "1-10, 8 = je réponds probablement"},
        "verdict": {"type": "string", "enum": ["send", "rewrite"]},
        "first_impression": {"type": "string", "description": "Ce que pense le recruteur en 5 secondes"},
        "ai_tells": {"type": "array", "items": {"type": "string"}},
        "invented_facts": {"type": "array", "items": {"type": "string"}},
        "cliches": {"type": "array", "items": {"type": "string"}},
        "problems": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["quote", "issue", "fix"],
                "properties": {"quote": {"type": "string"}, "issue": {"type": "string"},
                               "fix": {"type": "string"}},
            },
        },
        "rewrite_subject": {"type": "string"},
        "rewrite_body": {"type": "string", "description": "Version corrigée, sans signature"},
    },
}

REVIEWER_PERSONA = """Tu es le relecteur. Ton seul but : être TRÈS honnête. Pas de politesse, pas
d'encouragements, pas de "c'est un bon début". Tu joues un tech lead français qui recrute des
stagiaires et une chargée RH qui trie 200 mails par semaine, dont la moitié écrits par ChatGPT.
Tu cherches tout ce qui rend ce mail moins humain, moins crédible ou moins efficace :
- marqueurs de texte généré (structure trop symétrique, vocabulaire pompeux, phrases parfaites mais
  vides, enthousiasme forcé, tirets cadratins, triplets d'adjectifs, transitions de dissertation) ;
- faits inventés : compare CHAQUE affirmation au PROFIL et à la CIBLE fournis. Est une invention : un
  fait, chiffre, techno, expérience, rôle, préférence personnelle ou lien de cause absent du profil.
  N'est PAS une invention : une reformulation fidèle ou un résumé d'un fait du profil (ex : "chaque commit"
  devenu "chaque pull request" alors que le rapport est publié dans la PR). Les reformulations un peu
  larges vont dans problems, pas dans invented_facts. Une vraie invention => score <= 4 et "rewrite" ;
- clichés de lettre de motivation française ;
- longueur, clarté de la demande, objet, fautes d'orthographe, ton (trop soumis ou trop familier) ;
- personnalisation de façade (nom de l'entreprise collé dans un texte générique).
Barème : 9-10 = je réponds tout de suite ; 8 = bon, je réponds probablement ; 6-7 = correct mais
oubliable ; <=5 = poubelle ou suspect. Sois avare des 9 et des 10.
Si le score est < 8, propose une réécriture qui corrige TOUS les problèmes sans rien inventer et
garde la voix du candidat. Si le score est >= 8, rewrite = le mail avec seulement les micro-corrections.
"""


def review_prompt(profile: dict, target: dict, subject: str, body: str, step: int,
                  history: list[dict], lint_warnings: list[str]) -> str:
    if step:
        kind = "relance"
    elif target.get("kind") == "person" and not target.get("contact_email"):
        kind = "note d'invitation LinkedIn (300 caractères max, pas d'objet)"
    elif not target.get("contact_email"):
        kind = "formulaire en ligne"
    else:
        kind = target["kind"]
    return f"""{REVIEWER_PERSONA}
{RULES}
TYPE : {kind} (étape {step})

PROFIL (vérité de référence sur le candidat) :
{json.dumps(_profile_facts(profile), ensure_ascii=False, indent=1)}

CIBLE (vérité de référence sur l'entreprise) :
{json.dumps(_target_facts(target), ensure_ascii=False, indent=1)}

MAILS PRÉCÉDENTS DU FIL :
{_history(history)}

ALERTES AUTOMATIQUES : {"; ".join(lint_warnings) or "aucune"}

MAIL À JUGER :
Objet : {subject}
---
{body}
---
Réponds uniquement avec le JSON demandé. Tout en français.
"""


# ---------------------------------------------------------------- classification des réponses

REPLY_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["category", "summary"],
    "properties": {
        "category": {"type": "string",
                     "enum": ["interview", "positive", "rejection", "auto_reply", "other"]},
        "summary": {"type": "string", "description": "Une phrase en français"},
    },
}


def reply_prompt(sender: str, subject: str, text: str) -> str:
    return f"""Classe cette réponse reçue par un étudiant qui a candidaté à un stage.
interview = propose un entretien / un appel / demande des disponibilités
positive = intérêt, demande d'infos, transmis à quelqu'un
rejection = refus, pas de stage, poste pourvu
auto_reply = absence, accusé de réception automatique
other = le reste
De : {sender}
Objet : {subject}
---
{text[:4000]}
---
JSON uniquement."""


# ---------------------------------------------------------------- helpers

def _profile_facts(p: dict) -> dict:
    keys = ["name", "title", "school", "program", "internship", "next_step", "roles_wanted", "skills",
            "languages_spoken", "experiences", "projects", "what_i_want", "tone", "github", "portfolio",
            "linkedin"]
    return {k: p[k] for k in keys if p.get(k)}


def _target_facts(t: dict) -> dict:
    keys = ["kind", "company", "contact_name", "contact_role", "title", "location", "description", "hook", "url"]
    out = {k: t[k] for k in keys if t.get(k)}
    if "description" in out:
        out["description"] = out["description"][:3000]
    return out


def _history(history: list[dict]) -> str:
    if not history:
        return "(aucun)"
    return "\n\n".join(f"[{h.get('sent_at') or 'brouillon'}] Objet : {h['subject']}\n{h['body']}" for h in history)
