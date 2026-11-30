# mac-agent

Agent local qui pilote un Mac en voyant son écran : à chaque étape il capture l'écran,
envoie la capture à un modèle de vision, puis exécute l'action décidée (clic, saisie,
raccourci clavier, défilement…).

## Prérequis

- macOS, Python 3.10+
- Deux permissions dans **Réglages Système > Confidentialité et sécurité** :
  - **Accessibilité** (pour la souris et le clavier)
  - **Enregistrement d'écran** (pour les captures)
- Un modèle de vision, au choix :
  - **Ollama en local** (recommandé, rien ne quitte la machine) : `brew install ollama`, puis `ollama pull qwen2.5vl`
  - ou une API compatible OpenAI (clé dans `MAC_AGENT_API_KEY`)

## Installation

```bash
cd mac-screen-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Utilisation (ligne de commande)

```bash
python -m agent "ouvre Safari et va sur https://example.com"
python -m agent "résume le contenu de la page ouverte" --confirm --max-steps 20
```

Options :

- `--provider ollama|openai` : fournisseur du modèle (défaut `ollama`, local)
- `--model <nom>` : modèle de vision
- `--max-steps N` : nombre maximal d'étapes (défaut 30)
- `--confirm` : valider chaque action au clavier avant exécution (recommandé au début)

## Interface web locale

```bash
python -m agent --serve --port 8765
```

Ouvre l'URL affichée (par exemple `http://127.0.0.1:8765/?token=...`) : la page montre la
dernière capture d'écran de l'agent, permet de saisir un objectif et suit les actions en
direct. Le serveur n'écoute que sur `127.0.0.1` et exige le jeton affiché au démarrage.
En mode `--serve`, les actions ne demandent pas de confirmation individuelle.

## Icône sur le bureau / dans le Dock

Sur le Mac, après l'installation :

```bash
bash scripts/create-launcher.sh
```

Ce script crée :

- `~/Desktop/Mac-Agent.app` : une app avec le logo (`assets/logo.png`) comme icône. Double-clic → démarre le serveur local et ouvre l'interface dans Safari. Glisse-la dans le Dock ou `Applications` pour un accès permanent.
- `~/Desktop/mac-agent.command` : raccourci en ligne de commande (demande l'objectif, lance avec `--confirm`).

Pour régénérer le logo : `python3 scripts/make-logo.py` (génère `assets/logo.png` et le jeu d'icônes `.iconset`).

## Variables d'environnement

| Variable | Rôle | Défaut |
|---|---|---|
| `MAC_AGENT_PROVIDER` | `ollama` ou `openai` | `ollama` |
| `MAC_AGENT_MODEL` | nom du modèle de vision | `qwen2.5vl:latest` / `gpt-4o` |
| `MAC_AGENT_BASE_URL` | URL du serveur (Ollama ou API) | `http://127.0.0.1:11434` / `https://api.openai.com/v1` |
| `MAC_AGENT_API_KEY` (ou `OPENAI_API_KEY`) | clé API (provider `openai`) | — |

## Sécurité et confidentialité

- L'espace d'actions est volontairement restreint : clic, double clic, déplacement, saisie
  de texte, raccourci clavier, défilement, glisser-déposer, attente, capture, `done`.
  Aucune action « système » (fichiers, terminal, réseau) n'est disponible directement.
- `--confirm` permet de bloquer toute action refusée avant exécution.
- Les coordonnées sont validées contre la taille réelle de l'écran.
- Sécurité pyautogui : déplacer la souris dans le coin supérieur gauche annule tout.
- Chaque exécution sauvegarde ses captures dans `runs/<date>/step-XXX.png` (audit local).
- **Confidentialité** : les captures d'écran sont envoyées au modèle configuré. Avec
  Ollama en local, rien ne quitte la machine ; avec une API distante, les captures y
  sont transmises. Le serveur web, lui, reste sur `127.0.0.1` avec jeton.

## Limites connues

- La saisie `type` vise du texte ASCII (les caractères accentués passent mal via
  pyautogui) ; utiliser plutôt des raccourcis ou copier-coller.
- La qualité dépend du modèle de vision choisi.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Structure

```
agent/
  __main__.py   CLI (python -m agent ...)
  loop.py       boucle agent : capture -> modèle -> action -> exécution
  screen.py     capture d'écran (screencapture, repli mss)
  control.py    souris/clavier via pyautogui (macOS uniquement)
  actions.py    schéma, validation et parsing des actions
  policy.py     confirmation humaine facultative
  llm.py        fournisseurs de modèle (Ollama local, API compatible OpenAI)
  server.py     interface web locale 127.0.0.1 + jeton
tests/          tests unitaires (stdlib unittest)
```
