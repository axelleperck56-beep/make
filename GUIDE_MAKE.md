# Guide : Créer un Agent IA Email sur Make.com

## Vue d'ensemble du workflow

```
┌──────────────┐    ┌───────────────┐    ┌──────────────┐    ┌─────────────────┐
│ Gmail Watch   │───▶│ HTTP Request  │───▶│ Parse JSON   │───▶│ Router          │
│ (trigger)    │    │ (Claude API)  │    │ (réponse IA) │    │                 │
└──────────────┘    └───────────────┘    └──────────────┘    │  ├─▶ Brouillon  │
                                                             │  └─▶ Notif      │
                                                             └─────────────────┘
```

Le scénario surveille Gmail toutes les 15 minutes, envoie chaque nouvel email à Claude pour analyse, puis selon le résultat :
- **Crée un brouillon de réponse** si une réponse est nécessaire
- **Envoie une notification** si l'email est classé urgent

---

## Étape 1 : Créer un compte Make.com

1. Aller sur [make.com](https://www.make.com)
2. Créer un compte (le plan gratuit permet 1 000 opérations/mois)
3. Se connecter au dashboard

---

## Étape 2 : Créer un nouveau scénario

1. Cliquer sur **"Create a new scenario"**
2. Tu peux soit construire manuellement (étapes ci-dessous), soit **importer le blueprint** fourni

### Option rapide : Importer le blueprint

1. Dans Make.com, aller dans **Scenarios** → cliquer sur **"Import Blueprint"** (icône ⬆️ en bas à gauche de l'éditeur)
2. Coller le contenu du fichier `make_blueprint.json`
3. Configurer les connexions (Gmail + clé API Anthropic)
4. C'est prêt !

---

## Étape 3 : Construire le workflow manuellement

### Module 1 — Gmail : Watch Emails (Trigger)

C'est le déclencheur du scénario.

1. Ajouter le module **Gmail → Watch Emails**
2. **Connecter ton compte Gmail** : cliquer sur "Add" → autoriser l'accès OAuth
3. Configurer :
   - **Folder** : `INBOX`
   - **Filter** : `UNSEEN` (non lus uniquement)
   - **Maximum number of results** : `10`
4. **Scheduling** : toutes les 15 minutes (modifiable)

### Module 2 — HTTP : Appel API Claude (Anthropic)

C'est le cœur de l'agent : on envoie l'email à Claude pour analyse.

1. Ajouter le module **HTTP → Make a request**
2. Configurer :
   - **URL** : `https://api.anthropic.com/v1/messages`
   - **Method** : `POST`
   - **Headers** :
     | Nom | Valeur |
     |-----|--------|
     | `x-api-key` | ta clé API Anthropic (`sk-ant-...`) |
     | `anthropic-version` | `2023-06-01` |
     | `content-type` | `application/json` |
   - **Body type** : `Raw`
   - **Content type** : `JSON (application/json)`
   - **Request content** :

```json
{
  "model": "claude-sonnet-4-6",
  "max_tokens": 1024,
  "system": "Tu es un assistant email intelligent. Tu analyses les emails et fournis une classification structurée.\n\nPour chaque email :\n1. Classifier (urgent, action_requise, informatif, notification, newsletter, spam)\n2. Résumer en 1-2 phrases\n3. Priorité (1=critique, 5=ignorable)\n4. Décider si réponse nécessaire\n5. Rédiger un brouillon si oui\n\nRègles : réponds dans la MÊME LANGUE que l'email. Ne réponds jamais aux newsletters/spam/notifications.\n\nRéponds UNIQUEMENT en JSON : {\"classification\": \"...\", \"summary\": \"...\", \"priority\": 1-5, \"needs_reply\": true/false, \"reason_no_reply\": \"...\", \"reply_draft\": \"...\", \"tags\": [...]}",
  "messages": [
    {
      "role": "user",
      "content": "Analyse cet email :\n\nDe : {{1.from}}\nObjet : {{1.subject}}\nDate : {{1.date}}\n---\n{{substring(1.text; 0; 3000)}}"
    }
  ]
}
```

> **Note** : `{{1.from}}`, `{{1.subject}}`, etc. sont les variables du module Gmail (module 1).

### Module 3 — JSON : Parse Response

On parse la réponse JSON de Claude.

1. Ajouter le module **JSON → Parse JSON**
2. **JSON string** : `{{2.data.content[0].text}}`

> Cela extrait le texte de la réponse Claude et le transforme en champs utilisables.

### Module 4 — Router : Diriger selon la classification

1. Ajouter un **Router** (clic droit → Add a router)
2. Créer **2 routes** :

#### Route A — Créer un brouillon de réponse

- **Filtre** : `{{3.needs_reply}}` est égal à `true`
- **Module** : **Gmail → Create a Draft**
  - **To** : `{{1.from}}`
  - **Subject** : `Re: {{1.subject}}`
  - **Content** : `{{3.reply_draft}}`
  - **Thread ID** : `{{1.threadId}}` (pour garder le fil de conversation)

#### Route B — Notification pour emails urgents

- **Filtre** : `{{3.classification}}` est égal à `urgent`
- **Module** : **Gmail → Send an Email** (ou Slack, Telegram, etc.)
  - **To** : ton adresse email
  - **Subject** : `🔴 URGENT : {{1.subject}}`
  - **Content** :
    ```
    Email urgent détecté !

    De : {{1.from}}
    Objet : {{1.subject}}

    Résumé IA : {{3.summary}}
    Priorité : {{3.priority}}/5
    ```

---

## Étape 4 : Configurer les connexions

### Connexion Gmail
1. Dans le module Gmail, cliquer sur **"Add"**
2. Se connecter avec ton compte Google
3. Autoriser les permissions (lecture + envoi + brouillons)

### Clé API Anthropic
1. Aller sur [console.anthropic.com](https://console.anthropic.com)
2. Créer une clé API
3. Dans Make.com, la stocker dans le header `x-api-key` du module HTTP
   - **Astuce** : utiliser un **Custom variable** Make.com pour ne pas la mettre en dur

---

## Étape 5 : Tester et activer

1. Cliquer sur **"Run once"** pour tester avec un email non lu
2. Vérifier que :
   - Claude retourne un JSON valide
   - Le brouillon est créé dans Gmail
   - La notification arrive si urgent
3. Si tout fonctionne → cliquer **"Activate"** (le toggle ON/OFF)

---

## Améliorations possibles

| Amélioration | Comment |
|-------------|---------|
| **Google Sheets log** | Ajouter un module Google Sheets pour logger chaque email analysé |
| **Notification Slack** | Remplacer le mail de notif par un message Slack |
| **Filtre anti-spam** | Ajouter une route pour supprimer automatiquement les spams |
| **Labels Gmail** | Ajouter un module Gmail → Add Label selon la classification |
| **Résumé quotidien** | Créer un 2e scénario déclenché 1x/jour qui agrège les résultats |

---

## Coûts estimés

| Service | Coût |
|---------|------|
| **Make.com** | Gratuit jusqu'à 1 000 ops/mois, puis ~9€/mois |
| **API Claude** | ~0.003€ par email analysé (Sonnet) |
| **Gmail API** | Gratuit |

Pour 30 emails/jour ≈ 900 ops Make/mois + ~2.70€ d'API Claude/mois.
