"""
Agent IA Email — Analyse les emails non lus et crée des brouillons de réponses.
"""

import argparse
import json
import os
import sys

import anthropic
from dotenv import load_dotenv

from gmail_client import GmailClient

load_dotenv()

SYSTEM_PROMPT = """Tu es un assistant email professionnel. Tu analyses les emails reçus et génères des réponses appropriées.

Pour chaque email, tu dois :
1. Classifier l'email (urgent, informatif, action_requise, spam, newsletter)
2. Résumer le contenu en 1-2 phrases
3. Décider si une réponse est nécessaire
4. Si oui, rédiger une réponse professionnelle et adaptée au ton de l'expéditeur

Règles :
- Réponds dans la même langue que l'email reçu
- Sois professionnel mais naturel
- Ne réponds PAS aux newsletters, notifications automatiques ou spam
- Pour les emails urgents, signale-le clairement dans le résumé
- Garde les réponses concises et pertinentes

Réponds TOUJOURS en JSON valide avec cette structure :
{
  "classification": "urgent|informatif|action_requise|spam|newsletter",
  "summary": "Résumé court de l'email",
  "needs_reply": true/false,
  "reply": "Texte de la réponse (null si needs_reply est false)",
  "priority": 1-5 (1 = plus urgent)
}"""


def analyze_email(client: anthropic.Anthropic, email: dict) -> dict:
    """Analyse un email avec Claude et retourne la classification + réponse."""
    email_content = (
        f"De : {email['from']}\n"
        f"Objet : {email['subject']}\n"
        f"Date : {email['date']}\n"
        f"---\n"
        f"{email['body'][:3000]}"  # Limiter la taille du corps
    )

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[
            {"role": "user", "content": f"Analyse cet email et génère une réponse si nécessaire :\n\n{email_content}"}
        ],
    )

    text = response.content[0].text

    # Extraire le JSON de la réponse
    try:
        # Gérer le cas où Claude entoure le JSON de ```json ... ```
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            text = text.split("```")[1].split("```")[0]
        return json.loads(text.strip())
    except (json.JSONDecodeError, IndexError):
        return {
            "classification": "informatif",
            "summary": "Erreur d'analyse",
            "needs_reply": False,
            "reply": None,
            "priority": 3,
        }


def process_emails(analyze_only=False, max_emails=10, label="INBOX"):
    """Processus principal : lit, analyse et répond aux emails."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("Erreur : ANTHROPIC_API_KEY non définie dans .env")
        sys.exit(1)

    claude = anthropic.Anthropic(api_key=api_key)
    gmail = GmailClient()

    print(f"Récupération des emails non lus (max {max_emails})...")
    emails = gmail.get_unread_emails(max_results=max_emails, label=label)

    if not emails:
        print("Aucun email non lu trouvé.")
        return

    print(f"{len(emails)} email(s) non lu(s) trouvé(s).\n")

    results = []

    for i, email in enumerate(emails, 1):
        print(f"[{i}/{len(emails)}] Analyse : {email['subject']}")
        analysis = analyze_email(claude, email)

        print(f"  Classification : {analysis['classification']}")
        print(f"  Priorité : {analysis['priority']}/5")
        print(f"  Résumé : {analysis['summary']}")
        print(f"  Réponse nécessaire : {'Oui' if analysis['needs_reply'] else 'Non'}")

        if analysis["needs_reply"] and analysis["reply"] and not analyze_only:
            # Préparer le sujet de la réponse
            subject = email["subject"]
            if not subject.lower().startswith("re:"):
                subject = f"Re: {subject}"

            draft = gmail.create_draft(
                to=email["from"],
                subject=subject,
                body=analysis["reply"],
                thread_id=email["thread_id"],
            )
            print(f"  → Brouillon créé (ID: {draft['id']})")
        elif analysis["needs_reply"] and analyze_only:
            print(f"  → Réponse suggérée (mode analyse) :")
            print(f"    {analysis['reply'][:200]}...")

        print()
        results.append({"email": email["subject"], "analysis": analysis})

    # Résumé final
    print("=" * 60)
    print("RÉSUMÉ")
    print("=" * 60)
    urgent = sum(1 for r in results if r["analysis"]["classification"] == "urgent")
    action = sum(1 for r in results if r["analysis"]["classification"] == "action_requise")
    replies = sum(1 for r in results if r["analysis"]["needs_reply"])
    print(f"  Emails traités : {len(results)}")
    print(f"  Urgents : {urgent}")
    print(f"  Actions requises : {action}")
    print(f"  Brouillons créés : {replies if not analyze_only else 0}")
    if analyze_only and replies:
        print(f"  Réponses suggérées : {replies} (mode analyse, aucun brouillon créé)")


def main():
    parser = argparse.ArgumentParser(description="Agent IA Email - Analyse et répond aux emails")
    parser.add_argument("--analyze-only", action="store_true", help="Analyser sans créer de brouillons")
    parser.add_argument("--max-emails", type=int, default=10, help="Nombre max d'emails à traiter")
    parser.add_argument("--label", default="INBOX", help="Label Gmail à filtrer")
    args = parser.parse_args()

    process_emails(
        analyze_only=args.analyze_only,
        max_emails=args.max_emails,
        label=args.label,
    )


if __name__ == "__main__":
    main()
