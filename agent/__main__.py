import argparse
import json
import sys

from .llm import LLMError, build_llm
from .loop import Agent
from .policy import Policy


def _confirm(action):
    print("Action proposée:", json.dumps(action, ensure_ascii=False))
    return input("Exécuter ? [o/N] ").strip().lower() in ("o", "oui", "y", "yes")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="mac-agent", description="Agent qui pilote un Mac en voyant son écran."
    )
    parser.add_argument("goal", nargs="?", help="objectif en langage naturel")
    parser.add_argument("--provider", help="ollama (défaut, local) ou openai")
    parser.add_argument("--model", help="nom du modèle (défaut: voir variables d'environnement)")
    parser.add_argument("--max-steps", type=int, default=30, help="nombre max d'étapes (défaut: 30)")
    parser.add_argument(
        "--confirm", action="store_true", help="demander confirmation avant chaque action"
    )
    parser.add_argument("--serve", action="store_true", help="démarrer l'interface web locale (127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="port du mode --serve (défaut: 8765)")
    args = parser.parse_args(argv)

    if args.serve:
        from .server import serve

        serve(args)
        return 0
    if not args.goal:
        parser.error("objectif requis (ou utilise --serve)")

    llm = build_llm(args.provider, model=args.model)
    policy = Policy(
        require_confirmation=args.confirm, confirm_callback=_confirm if args.confirm else None
    )

    def _on_event(event):
        if event["type"] != "action":
            print(json.dumps(event, ensure_ascii=False))

    agent = Agent(llm, max_steps=args.max_steps, policy=policy, event_callback=_on_event)
    history = agent.run(args.goal)
    print(json.dumps(history[-1], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except LLMError as e:
        print(f"erreur: {e}", file=sys.stderr)
        sys.exit(2)
