"""
Agent IA Email — Analyse, classifie et répond aux emails Gmail.

Fonctionnalités :
- Lecture des emails non lus
- Classification automatique (urgent, action_requise, informatif, newsletter, spam, notification)
- Résumé intelligent de chaque email
- Génération de brouillons de réponse via Claude
- Tableau de bord récapitulatif
- Mode analyse seule (sans créer de brouillons)
"""

import argparse
import json
import os
import sys
from datetime import datetime

import anthropic
from dotenv import load_dotenv

from gmail_client import GmailClient

load_dotenv()

# ─── Prompts système ───────────────────────────────────────────────────────────

CLASSIFIER_PROMPT = """Tu es un assistant email intelligent. Tu analyses les emails et fournis une classification structurée.

Pour chaque email, tu dois :
1. **Classifier** l'email dans une catégorie
2. **Résumer** le contenu en 1-2 phrases
3. **Évaluer** la priorité (1=critique, 5=ignorable)
4. **Décider** si une réponse humaine est nécessaire
5. **Rédiger** un brouillon de réponse si nécessaire

Catégories de classification :
- **urgent** : Demande nécessitant une action immédiate (deadline, problème critique)
- **action_requise** : Demande nécessitant une réponse ou action mais pas urgente
- **informatif** : Information utile à lire mais ne nécessitant pas de réponse
- **notification** : Notification automatique de service (banque, technique, sécurité)
- **newsletter** : Newsletter, promotions, offres commerciales
- **spam** : Spam ou email non sollicité

Règles pour la réponse :
- Réponds dans la MÊME LANGUE que l'email reçu
- Sois professionnel mais naturel, adapte le ton à l'expéditeur
- Ne réponds JAMAIS aux newsletters, notifications automatiques, spam ou no-reply
- Pour les emails urgents, signale-le clairement
- Garde les réponses concises et pertinentes
- Si l'expéditeur est un ami/proche, utilise un ton amical

Réponds UNIQUEMENT en JSON valide (sans markdown, sans ```), avec cette structure exacte :
{
  "classification": "urgent|action_requise|informatif|notification|newsletter|spam",
  "summary": "Résumé court de l'email",
  "priority": 1-5,
  "needs_reply": true/false,
  "reason_no_reply": "Raison si needs_reply est false (null sinon)",
  "reply_draft": "Texte de la réponse (null si needs_reply est false)",
  "tags": ["tag1", "tag2"]
}"""

BATCH_SUMMARY_PROMPT = """Tu es un assistant email. Voici un résumé de tous les emails analysés aujourd'hui.
Génère un rapport concis en français avec :
1. Vue d'ensemble (nombre d'emails par catégorie)
2. Actions prioritaires à prendre
3. Emails importants à ne pas manquer

Réponds en texte brut (pas de JSON), formaté de manière lisible."""

# ─── Classification couleurs terminal ──────────────────────────────────────────

COLORS = {
    "urgent": "\033[91m",       # Rouge
    "action_requise": "\033[93m",  # Jaune
    "informatif": "\033[94m",   # Bleu
    "notification": "\033[96m", # Cyan
    "newsletter": "\033[90m",   # Gris
    "spam": "\033[90m",         # Gris
    "reset": "\033[0m",
    "bold": "\033[1m",
    "green": "\033[92m",
}


def colorize(text, color_key):
    """Ajoute de la couleur au texte pour le terminal."""
    return f"{COLORS.get(color_key, '')}{text}{COLORS['reset']}"


# ─── Analyse avec Claude ──────────────────────────────────────────────────────

def analyze_email(client: anthropic.Anthropic, email: dict, model: str) -> dict:
    """Analyse un email avec Claude et retourne la classification + réponse."""
    email_content = (
        f"De : {email['from']}\n"
        f"À : {email['to']}\n"
        f"Objet : {email['subject']}\n"
        f"Date : {email['date']}\n"
        f"Labels : {', '.join(email.get('labels', []))}\n"
        f"---\n"
        f"{email['body'][:3000]}"
    )

    response = client.messages.create(
        model=model,
        max_tokens=1024,
        system=CLASSIFIER_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Analyse cet email :\n\n{email_content}",
            }
        ],
    )

    text = response.content[0].text

    try:
        # Nettoyer le JSON si Claude l'entoure de ```
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            text = text.split("```")[1].split("```")[0]
        result = json.loads(text.strip())
        # Valider les champs obligatoires
        required = ["classification", "summary", "priority", "needs_reply"]
        for field in required:
            if field not in result:
                result[field] = {"classification": "informatif", "summary": "?", "priority": 3, "needs_reply": False}[field]
        return result
    except (json.JSONDecodeError, IndexError):
        return {
            "classification": "informatif",
            "summary": "Erreur d'analyse — email non traité correctement",
            "priority": 3,
            "needs_reply": False,
            "reason_no_reply": "Erreur de parsing",
            "reply_draft": None,
            "tags": [],
        }


def generate_daily_summary(client: anthropic.Anthropic, results: list, model: str) -> str:
    """Génère un résumé global de tous les emails analysés."""
    summary_data = []
    for r in results:
        summary_data.append({
            "sujet": r["email"]["subject"],
            "de": r["email"]["from"],
            "classification": r["analysis"]["classification"],
            "priorite": r["analysis"]["priority"],
            "resume": r["analysis"]["summary"],
            "reponse_necessaire": r["analysis"]["needs_reply"],
        })

    response = client.messages.create(
        model=model,
        max_tokens=2048,
        system=BATCH_SUMMARY_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Voici les {len(results)} emails analysés :\n\n{json.dumps(summary_data, ensure_ascii=False, indent=2)}",
            }
        ],
    )
    return response.content[0].text


# ─── Affichage ─────────────────────────────────────────────────────────────────

def print_analysis(index: int, total: int, email: dict, analysis: dict):
    """Affiche l'analyse d'un email de manière formatée."""
    classification = analysis.get("classification", "informatif")
    priority = analysis.get("priority", 3)

    priority_icons = {1: "🔴", 2: "🟠", 3: "🟡", 4: "🔵", 5: "⚪"}
    icon = priority_icons.get(priority, "⚪")

    print(f"\n{'─' * 60}")
    print(f"  {colorize(f'[{index}/{total}]', 'bold')} {icon} {colorize(classification.upper(), classification)}")
    print(f"  De : {email['from']}")
    print(f"  Objet : {email['subject']}")
    print(f"  Priorité : {priority}/5")
    print(f"  Résumé : {analysis['summary']}")

    if analysis.get("tags"):
        print(f"  Tags : {', '.join(analysis['tags'])}")

    if analysis.get("needs_reply"):
        print(f"  {colorize('→ Réponse nécessaire', 'green')}")
    else:
        reason = analysis.get("reason_no_reply", "")
        if reason:
            print(f"  → Pas de réponse : {reason}")


def print_final_summary(results: list, analyze_only: bool):
    """Affiche le tableau récapitulatif final."""
    print(f"\n{'═' * 60}")
    print(f"  {colorize('RAPPORT EMAIL', 'bold')}  —  {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    print(f"{'═' * 60}")

    # Compteurs par catégorie
    categories = {}
    for r in results:
        cat = r["analysis"]["classification"]
        categories[cat] = categories.get(cat, 0) + 1

    print(f"\n  📊 Répartition ({len(results)} emails) :")
    for cat, count in sorted(categories.items(), key=lambda x: -x[1]):
        bar = "█" * count + "░" * (max(c for c in categories.values()) - count)
        print(f"     {colorize(cat.ljust(16), cat)} {bar} {count}")

    # Stats
    urgent = sum(1 for r in results if r["analysis"]["classification"] == "urgent")
    action = sum(1 for r in results if r["analysis"]["classification"] == "action_requise")
    replies = sum(1 for r in results if r["analysis"]["needs_reply"])
    newsletters = sum(1 for r in results if r["analysis"]["classification"] in ("newsletter", "spam"))

    print(f"\n  📬 Résumé :")
    print(f"     Emails traités     : {len(results)}")
    if urgent:
        print(f"     {colorize(f'Urgents            : {urgent}', 'urgent')}")
    if action:
        print(f"     {colorize(f'Actions requises    : {action}', 'action_requise')}")
    print(f"     Réponses créées    : {replies if not analyze_only else 0}")
    if analyze_only and replies:
        print(f"     Réponses suggérées : {replies} (mode analyse)")
    print(f"     Newsletters/spam   : {newsletters}")

    # Top priorités
    priority_emails = sorted(
        [r for r in results if r["analysis"]["priority"] <= 2],
        key=lambda x: x["analysis"]["priority"],
    )
    if priority_emails:
        print(f"\n  🔥 Emails prioritaires :")
        for r in priority_emails[:5]:
            print(f"     [{r['analysis']['priority']}/5] {r['email']['subject'][:50]}")
            print(f"           → {r['analysis']['summary'][:80]}")


# ─── Processus principal ──────────────────────────────────────────────────────

def process_emails(
    analyze_only=False,
    max_emails=10,
    label="INBOX",
    model="claude-sonnet-4-6",
    daily_summary=False,
    category_filter=None,
):
    """Processus principal : lit, analyse et répond aux emails."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("❌ Erreur : ANTHROPIC_API_KEY non définie dans .env")
        sys.exit(1)

    claude = anthropic.Anthropic(api_key=api_key)
    gmail = GmailClient()

    print(f"\n{'═' * 60}")
    print(f"  🤖 Agent IA Email — {gmail.get_profile_email()}")
    print(f"  📅 {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    print(f"{'═' * 60}")
    print(f"\n  Récupération des emails non lus (max {max_emails})...")

    emails = gmail.get_unread_emails(max_results=max_emails, label=label)

    if not emails:
        print("  ✅ Aucun email non lu trouvé. Boîte propre !")
        return

    print(f"  📨 {len(emails)} email(s) non lu(s) trouvé(s).")

    results = []

    for i, email in enumerate(emails, 1):
        print(f"\n  ⏳ Analyse {i}/{len(emails)} : {email['subject'][:50]}...")
        analysis = analyze_email(claude, email, model)

        # Filtrer par catégorie si demandé
        if category_filter and analysis["classification"] not in category_filter:
            print(f"  ⏭️  Ignoré (catégorie: {analysis['classification']})")
            continue

        print_analysis(i, len(emails), email, analysis)

        # Créer un brouillon si nécessaire
        if analysis.get("needs_reply") and analysis.get("reply_draft") and not analyze_only:
            subject = email["subject"]
            if not subject.lower().startswith("re:"):
                subject = f"Re: {subject}"

            draft = gmail.create_draft(
                to=email["from"],
                subject=subject,
                body=analysis["reply_draft"],
                thread_id=email["thread_id"],
            )
            print(f"  {colorize(f'✉️  Brouillon créé (ID: {draft[\"id\"]})', 'green')}")
        elif analysis.get("needs_reply") and analyze_only:
            print(f"  📝 Réponse suggérée :")
            reply = analysis.get("reply_draft", "")
            if reply:
                for line in reply.split("\n"):
                    print(f"     │ {line}")

        results.append({"email": email, "analysis": analysis})

    # Résumé final
    print_final_summary(results, analyze_only)

    # Résumé quotidien avec Claude
    if daily_summary and results:
        print(f"\n{'─' * 60}")
        print(f"  📋 Résumé quotidien (généré par IA) :")
        print(f"{'─' * 60}")
        summary = generate_daily_summary(claude, results, model)
        print(f"\n{summary}")

    return results


def main():
    parser = argparse.ArgumentParser(
        description="🤖 Agent IA Email — Analyse, classifie et répond à vos emails",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples d'utilisation :
  python email_agent.py                          # Analyser et créer des brouillons
  python email_agent.py --analyze-only           # Analyser sans créer de brouillons
  python email_agent.py --max-emails 20          # Traiter 20 emails
  python email_agent.py --daily-summary          # Avec résumé quotidien IA
  python email_agent.py --filter urgent action_requise  # Seulement urgent + action
        """,
    )
    parser.add_argument(
        "--analyze-only", action="store_true",
        help="Analyser sans créer de brouillons",
    )
    parser.add_argument(
        "--max-emails", type=int, default=10,
        help="Nombre max d'emails à traiter (défaut: 10)",
    )
    parser.add_argument(
        "--label", default="INBOX",
        help="Label Gmail à filtrer (défaut: INBOX)",
    )
    parser.add_argument(
        "--model", default="claude-sonnet-4-6",
        help="Modèle Claude à utiliser (défaut: claude-sonnet-4-6)",
    )
    parser.add_argument(
        "--daily-summary", action="store_true",
        help="Générer un résumé quotidien IA en fin de traitement",
    )
    parser.add_argument(
        "--filter", nargs="+", default=None,
        choices=["urgent", "action_requise", "informatif", "notification", "newsletter", "spam"],
        help="Filtrer par catégorie(s)",
    )

    args = parser.parse_args()

    process_emails(
        analyze_only=args.analyze_only,
        max_emails=args.max_emails,
        label=args.label,
        model=args.model,
        daily_summary=args.daily_summary,
        category_filter=args.filter,
    )


if __name__ == "__main__":
    main()
