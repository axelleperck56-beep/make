# AI Email Agent

Agent IA qui analyse votre boîte mail Gmail, classifie les emails et génère des brouillons de réponses intelligentes avec Claude.

## Fonctionnalités

- **Lecture automatique** des emails non lus
- **Classification IA** en 6 catégories : urgent, action requise, informatif, notification, newsletter, spam
- **Priorisation** de 1 (critique) à 5 (ignorable)
- **Génération de réponses** adaptées au ton et à la langue de l'expéditeur
- **Mode brouillon** : les réponses ne sont jamais envoyées automatiquement
- **Résumé quotidien** généré par IA
- **Filtrage** par catégorie, label ou recherche Gmail
- **Tableau de bord** récapitulatif coloré dans le terminal

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Gmail API   │────▶│  Email Agent  │────▶│  Claude API  │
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
# Éditer .env avec votre clé API Anthropic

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
3. Activer l'**API Gmail**
4. Créer des identifiants **OAuth 2.0** (type "Application de bureau")
5. Télécharger le fichier `credentials.json`
6. Le placer à la racine du projet
7. Lancer `python setup_gmail.py` pour générer le token

## Utilisation

```bash
# Analyser les emails non lus et créer des brouillons de réponse
python email_agent.py

# Analyser uniquement (sans créer de brouillons)
python email_agent.py --analyze-only

# Limiter le nombre d'emails traités
python email_agent.py --max-emails 20

# Filtrer par catégorie
python email_agent.py --filter urgent action_requise

# Générer un résumé quotidien IA
python email_agent.py --daily-summary

# Combiner les options
python email_agent.py --analyze-only --max-emails 5 --daily-summary --filter urgent
```

### Options disponibles

| Option | Description | Défaut |
|--------|-------------|--------|
| `--analyze-only` | Analyser sans créer de brouillons | `false` |
| `--max-emails N` | Nombre max d'emails à traiter | `10` |
| `--label LABEL` | Label Gmail à filtrer | `INBOX` |
| `--model MODEL` | Modèle Claude à utiliser | `claude-sonnet-4-6` |
| `--daily-summary` | Résumé quotidien IA en fin de traitement | `false` |
| `--filter CAT...` | Filtrer par catégorie(s) | toutes |

### Catégories de classification

| Catégorie | Description |
|-----------|-------------|
| `urgent` | Action immédiate requise (deadline, problème critique) |
| `action_requise` | Réponse nécessaire mais pas urgente |
| `informatif` | Information utile, pas de réponse nécessaire |
| `notification` | Notification automatique (banque, sécurité, technique) |
| `newsletter` | Newsletter, promotions, offres commerciales |
| `spam` | Email non sollicité |

## Fichiers

| Fichier | Rôle |
|---------|------|
| `email_agent.py` | Agent principal — analyse, classification, réponses |
| `gmail_client.py` | Client Gmail — lecture, recherche, brouillons, labels |
| `setup_gmail.py` | Configuration OAuth2 Gmail |
| `requirements.txt` | Dépendances Python |
| `.env.example` | Modèle de configuration |

## Sécurité

- Les réponses sont **toujours créées en brouillon** — jamais envoyées automatiquement
- Les credentials OAuth sont stockées localement (`token.json`)
- Aucune donnée email n'est stockée de façon permanente
- Le corps des emails est tronqué à 3000 caractères avant envoi à Claude
