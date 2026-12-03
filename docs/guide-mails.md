# Ce qui fait un bon mail de candidature (synthèse de la recherche, décembre 2026)

Ces règles sont codées dans `postule/prompts.py` (rédacteur + relecteur) et dans le contrôle automatique `lint()`.

## Ce que disent les sources

| Point | Ce qui marche | Source |
|---|---|---|
| Objet | Type de candidature + poste + période + nom. Sobre, pour qu'on le retrouve en cherchant. | L'Étudiant, CIDJ |
| Longueur | Court. Les données « cold email » donnent le meilleur taux de réponse vers 50-120 mots, 2-3 paragraphes. | Reply.io, lemlist, Instantly |
| Personnalisation | Montrer qu'on connaît l'entreprise et ce qu'on peut lui apporter, sans recopier le CV. Une personnalisation de façade (juste le nom collé) ne sert à rien : Reply.io mesure même −6 % avec de simples variables. | CIDJ, Reply.io, Woodpecker |
| Preuve | Pour l'informatique : un lien GitHub / portfolio vers un projet concret. | Proton, conseils recruteurs |
| Relance | 7 à 10 jours après, polie, courte, sans insister. Les meilleures séquences font 3 messages au total ; au-delà, le taux baisse. | aufutur.fr, Hunter |
| Volume | Les petites séries ciblées (21-50 destinataires) répondent 2-3× mieux que les envois de masse (6,2 % contre 2,4 %). | Hunter |
| Timing | Pas le samedi soir ni pendant les vacances ; jours ouvrés. | aufutur.fr |
| Signes d'IA | Ton poli mais générique, vocabulaire « parfait », affirmations sans preuve, incohérences avec le CV, mots typiques. Les recruteurs le repèrent, et une partie s'en fiche *si* le mail est précis. | Entrepreneur, Reed, Cake, Coursera |

## Règles appliquées par l'outil

1. **Première phrase** = qui, quoi, quand. Jamais « Je me permets… ».
2. **Un hook vrai** : pourquoi *cette* boîte, avec tes mots. C'est le champ `hook` : le remplir, c'est 80 % de l'effet « humain ».
3. **Une preuve** : un projet, un résultat, un lien.
4. **Une demande facile** : 15 minutes, ou le nom de la bonne personne.
5. **Rien d'inventé** : le relecteur compare chaque phrase à ton `profile.yaml`. Un fait inventé = note ≤ 4, jamais d'envoi auto.
6. **Ta voix** : `writing_sample` dans le profil. L'agent imite ton rythme.
7. **Relance J+7** dans le même fil (`Re:`), 40-70 mots, un élément nouveau, une porte de sortie.

## Envoi et légalité

- **Gmail perso** : rester autour de 20-30 mails/jour, espacés de quelques minutes, sur les heures de bureau. Google demande un taux de plaintes spam sous 0,1 % et rejette les expéditeurs au-dessus de 0,3 %. Les limites « bulk » (5000/jour) ne te concernent pas, mais un compte perso qui envoie 200 mails identiques d'un coup finit en spam.
- **CNIL** : écrire à une adresse pro au sujet de son activité pro est toléré (intérêt légitime), à condition de respecter un refus immédiatement. L'outil arrête toute relance dès qu'une réponse arrive. Ne devine pas d'adresses en masse (prenom.nom@…) : la CNIL encadre cette pratique.
- **Job boards** : LinkedIn, Indeed, WTTJ interdisent les robots de candidature dans leurs CGU (risque de bannissement). L'outil prépare donc le texte et tu cliques toi-même.

## Sources

- [L'Étudiant : e-mail d'accompagnement de candidature](https://www.letudiant.fr/jobsstages/lettres-de-motivation_1/e-mail-d-accompagnement-de-candidature-pour-une-alternance-un-stage-ou-un-emploi.html)
- [L'Étudiant : candidature spontanée pour un stage](https://www.letudiant.fr/jobsstages/lettres-de-motivation_1/candidature-spontanee-pour-un-stage-notre-modele-et-nos-conseils.html)
- [CIDJ : décrocher et réussir ses entretiens de stage](https://www.cidj.com/travailler/denicher-un-stage/decrocher-et-reussir-ses-entretiens-de-stage)
- [Welcome to the Jungle : mail de candidature spontanée](https://www.welcometothejungle.com/fr/articles/mail-candidature-spontanee)
- [makesense : rédiger le mail d'envoi du CV](https://jobs.makesense.org/fr/media/guide-candidat/rediger-mail-envoi-cv)
- [aufutur.fr : erreurs de candidature spontanée](https://aufutur.fr/vie-etudiante/candidature-spontanee-erreurs-a-eviter/)
- [Proton : job application email](https://proton.me/fr/business/blog/job-application-email)
- [Hunter : The State of Cold Email 2025](https://hunter.io/the-state-of-cold-email-2025)
- [Reply.io : How to write better cold emails (PDF)](https://reply.io/wp-content/uploads/How-to-write-better-cold-emails-Reply-Research.pdf)
- [lemlist : cold email best practices](https://help.lemlist.com/en/articles/4452701-cold-email-best-practices-to-increase-reply-rates)
- [Instantly : cold email benchmark](https://instantly.ai/report-page)
- [Belkins : cold email response rates 2026](https://belkins.io/blog/cold-email-response-rates?08608ed1_page=1)
- [Entrepreneur : employers can tell if you used ChatGPT](https://www.entrepreneur.com/business-news/employers-can-tell-if-you-used-chatgpt-to-write-your-resume/)
- [Reed : seven ways to spot AI on a CV or cover letter](https://www.reed.com/articles/seven-ways-to-spot-ai-on-a-cv-or-covering-letter)
- [Cake : AI to write cover letter](https://www.cake.me/resources/ai-to-write-cover-letter)
- [CNIL : reconstitution d'adresses électroniques professionnelles](https://www.cnil.fr/fr/reconstitution-adresses-professionnelles-quel-cadre)
- [CNIL : communications électroniques aux prospects](https://www.cnil.fr/fr/communication-electronique-quelles-regles)
- [Google : Email sender guidelines FAQ](https://support.google.com/mail/answer/14229414?hl=en)
