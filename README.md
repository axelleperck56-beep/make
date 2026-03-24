# AI Email Agent

Agent IA qui analyse votre boîte mail Gmail et génère des brouillons de réponses intelligentes avec Claude.

## Fonctionnalités

- Lecture automatique des emails non lus
- Analyse du contenu et du contexte de chaque email
- Classification (urgent, informatif, action requise, spam)
- Génération de brouillons de réponses adaptées
- Mode révision : les réponses sont créées en brouillon, jamais envoyées automatiquement

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Gmail API  │────▶│  Email Agent  │────▶│  Claude API  │
│  (lecture)   │     │  (Python)    │     │  (analyse)   │
└─────────────┘     └──────────────┘     └─────────────┘
                           │
                           ▼
                    ┌──────────────┐
                    │ Gmail Drafts │
                    │ (brouillons) │
                    └──────────────┘
```

## Installation

```bash
# 1. Cloner le repo
git clone <repo-url>
cd make

# 2. Créer un environnement virtuel
python3 -m venv venv
source venv/bin/activate

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Configurer les variables d'environnement
cp .env.example .env
# Éditer .env avec vos clés API

# 5. Configurer l'accès Gmail (OAuth2)
python setup_gmail.py
```

## Configuration

### Variables d'environnement (.env)

```
ANTHROPIC_API_KEY=sk-ant-...        # Clé API Claude
GMAIL_CREDENTIALS_FILE=credentials.json  # Fichier OAuth2 Google
```

### Obtenir les credentials Gmail

1. Aller sur [Google Cloud Console](https://console.cloud.google.com/)
2. Créer un projet ou en sélectionner un
3. Activer l'API Gmail
4. Créer des identifiants OAuth 2.0 (type "Application de bureau")
5. Télécharger le fichier `credentials.json`
6. Le placer à la racine du projet

## Utilisation

```bash
# Analyser les emails non lus et créer des brouillons
python email_agent.py

# Analyser uniquement (sans créer de brouillons)
python email_agent.py --analyze-only

# Limiter le nombre d'emails traités
python email_agent.py --max-emails 5

# Filtrer par label
python email_agent.py --label INBOX
```

## Sécurité

- Les réponses sont **toujours créées en brouillon** — jamais envoyées automatiquement
- Les credentials OAuth sont stockées localement
- Aucune donnée email n'est stockée de façon permanente
