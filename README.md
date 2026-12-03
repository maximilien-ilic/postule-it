# postule-it

Outil de recherche de stage : il rédige tes mails de candidature, les fait relire par un agent ChatGPT
très honnête, les envoie depuis ton Gmail, relance à J+7 dans le même fil, détecte les réponses,
affiche tout dans un board et te notifie sur Discord.

```
cible (CSV / board / France Travail)
   └─> rédaction (ChatGPT)  ─> contrôle auto (clichés, longueur)  ─> relecteur honnête (ChatGPT)
         note < 8 ou fait inventé ? ─> réécriture, 2 tours max
   └─> board « À valider »  (ou envoi auto si AUTO_SEND=true et note >= 8)
   └─> envoi Gmail (jours ouvrés, 9-12h / 14-17h, 25/jour max, espacés de 4-11 min)
   └─> J+7 sans réponse : relance rédigée + relue, même fil (Re:)
   └─> IMAP toutes les 5 min : réponse ? classée (entretien / positif / refus / auto) ─> relances stoppées
   └─> Discord : à valider, envoyé, réponse, entretien, refus, point du jour à 18h
```

Offres **sans email** (LinkedIn, Indeed, WTTJ, JobTeaser…) : l'outil écrit le texte de motivation,
tu cliques « Postuler » sur le site, puis « J'ai postulé » dans le board. Il te rappelle de relancer à J+7.
Pas de robot qui remplit les formulaires : c'est interdit par leurs CGU et ça fait bannir le compte.

## Installation (10 min)

```bash
uv sync
uv run postule init          # crée .env et profile.yaml
```

1. **profile.yaml** : remplis avec des faits vrais. Le relecteur considère tout le reste comme inventé.
   Colle un vrai message écrit par toi dans `writing_sample` : c'est ce qui rend les mails humains.
   Mets ton CV dans `data/CV.pdf`.
2. **Gmail** : active la validation en 2 étapes, puis crée un mot de passe d'application
   (Compte Google > Sécurité > Mots de passe des applications). Mets-le dans `MAIL_PASSWORD`.
3. **Discord** : salon > Modifier > Intégrations > Webhooks > Nouveau > copier l'URL dans `DISCORD_WEBHOOK_URL`.
4. **Agent ChatGPT** : `LLM_BACKEND=codex` utilise ton abonnement ChatGPT via le CLI `codex`
   (`codex login` si besoin). Avec une clé API : `LLM_BACKEND=openai`, `OPENAI_API_KEY`, `OPENAI_MODEL`.
5. Vérifie : `uv run postule test`

## Utilisation

```bash
uv run postule import cibles.csv        # format : targets.example.csv
uv run postule run                      # board http://localhost:8765 + moteur en continu
```

Dans le board :
- **À valider** : lis le mail et le verdict du relecteur, corrige, « Relire avec l'agent », puis « Valider l'envoi ».
- **À postuler sur le site** : « Copier le texte », postule, « J'ai postulé ».
- Ajoute des cibles avec « + Ajouter une cible ». **Remplis le champ « Pourquoi cette boîte »**.

Faire juger un mail écrit ailleurs (1re ligne = objet) :
```bash
uv run postule review mon_mail.txt --company "Doctolib" --hook "ta raison"
```

Recevoir sur ta propre boîte le vrai mail prévu pour une cible (l'entreprise ne reçoit rien) :
```bash
uv run postule send-test 8      # 8 = id de la cible
```

Cibler une personne (CTO, RSSI…) : type « Personne » dans le board ou `kind=person` dans le CSV
(colonnes `contact_role`, `linkedin_url`). L'outil écrit une invitation LinkedIn de 300 caractères max,
tu l'envoies toi-même puis tu cliques « J'ai envoyé l'invitation ».

Le modèle de mail validé (« version E ») est dans `postule/prompts.py` (`MODEL_EMAIL`).

Autres commandes : `postule tick` (un seul passage), `postule board`, `postule digest`,
`postule france-travail "stage développeur" --departement 69` (clés sur francetravail.io).

Lancer en tâche de fond (systemd utilisateur) :
```ini
# ~/.config/systemd/user/postule.service
[Service]
WorkingDirectory=%h/orca/projects/postule-it
ExecStart=/usr/bin/uv run postule run
Restart=on-failure
[Install]
WantedBy=default.target
```
`systemctl --user enable --now postule`

## Réglages (.env)

| Variable | Défaut | Effet |
|---|---|---|
| `AUTO_SEND` | false | true = envoie sans validation si note >= `REVIEW_MIN_SCORE` et aucun fait inventé |
| `REVIEW_MIN_SCORE` | 8 | seuil du relecteur |
| `DAILY_LIMIT` | 25 | mails/jour max (reste bas sur un Gmail perso) |
| `FOLLOWUP_DAYS` | 7 | relances, ex. `7,14` pour deux relances |
| `SEND_HOURS` | 9-12,14-17 | créneaux d'envoi, heure de Paris, lundi-vendredi |

Les conseils et leurs sources sont dans [docs/guide-mails.md](docs/guide-mails.md).
