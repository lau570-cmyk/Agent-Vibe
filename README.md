# mac-agent

Agent local qui pilote un Mac en voyant son écran : à chaque étape il capture l'écran,
envoie la capture à un modèle de vision, puis exécute l'action décidée (clic, saisie,
raccourci clavier, défilement…).

## Prérequis

- macOS, **Python 3.10+ recommandé (3.12+ conseillé)** : le Python 3.9 système livré avec macOS peut causer des échecs de compilation, voir « Dépannage »
- Deux permissions dans **Réglages Système > Confidentialité et sécurité** :
  - **Accessibilité** (pour la souris et le clavier)
  - **Enregistrement d'écran** (pour les captures)
- Un modèle de vision, au choix :
  - **Ollama en local** (recommandé, rien ne quitte la machine) : `brew install ollama`, puis `ollama pull qwen3-vl:8b`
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

Ce script crée (dans `~/Applications`, fiable même si le Bureau est synchronisé iCloud) :

- `~/Applications/Mac-Agent.app` : une app avec le logo (`assets/logo.png`) comme icône. Double-clic → démarre le serveur local et ouvre l'interface dans Safari. Ouvre-la via **Finder → Applications**, puis glisse-la dans le **Dock** pour un accès permanent en un clic.
- `~/Applications/mac-agent.command` : raccourci en ligne de commande (demande l'objectif, lance avec `--confirm`). Double-clic → s'ouvre dans Terminal, qui a déjà les permissions : c'est le chemin le plus simple pour un premier test (`bash ~/Applications/mac-agent.command`).

Le Bureau n'est pas utilisé volontairement : s'il est synchronisé via iCloud (« Bureau et Documents »), les icônes et fichiers qui y sont déposés peuvent finir dans le nuage ou la corbeille iCloud.

Pour régénérer le logo : `python3 scripts/make-logo.py` (génère `assets/logo.png` et le jeu d'icônes `.iconset`).

## Variables d'environnement

| Variable | Rôle | Défaut |
|---|---|---|
| `MAC_AGENT_PROVIDER` | `ollama` ou `openai` | `ollama` |
| `MAC_AGENT_MODEL` | nom du modèle de vision | `qwen3-vl:8b` / `gpt-4o` |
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

## Dépannage

**`ERROR: Failed building wheel for pyobjc-core` pendant `pip install -r requirements.txt`**
Cause : pip tente de compiler pyobjc depuis les sources et échoue avec les Xcode récents (warnings `-Werror`).
Solutions, dans l'ordre :
1. Mettre à jour pip puis réessayer : `python3 -m pip install --upgrade pip` (les versions épinglées de pyobjc dans `requirements.txt` fournissent des roues précompilées, aucune compilation)
2. Si ça échoue encore, utiliser un Python récent (3.12/3.13 depuis [python.org](https://www.python.org/downloads/)) :
   ```bash
   cd ~/Agent-Vibe && rm -rf .venv
   /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -m venv .venv
   source .venv/bin/activate && pip install -r requirements.txt
   ```

**`command not found: python3`** → installer Python depuis [python.org](https://www.python.org/downloads/) (case « Add Python to PATH » cochée).

**`screencapture ... returned non-zero exit status 1` / `could not create image from display`** (ou `RuntimeError: capture d'écran refusée par macOS`) → la permission Enregistrement d'écran n'est pas effective pour Terminal. Vérifie, dans l'ordre :
1. Réglages Système → Confidentialité et sécurité → **« Enregistrement de l'écran et des sons du système »** (pas la section « sons uniquement ») → **Terminal** doit être coché ✅
2. **Quitte complètement Terminal (`Cmd+Q`) et rouvre-le** : la permission n'est prise en compte qu'au lancement
3. Si l'entrée Terminal semble périmée : bouton **« - »** pour la retirer, `Cmd+Q` Terminal, puis « + » → `/Applications/Utilities/Terminal.app` → coche-la, `Cmd+Q` Terminal, rouvre
4. Si une alerte système « Terminal veut enregistrer l'écran » apparaît → clique « Autoriser »
5. Diagnostic direct : `screencapture /tmp/x.png && ls -la /tmp/x.png` — si ça échoue encore, la permission n'est toujours pas accordée
6. Pour l'app du bureau : idem avec **Mac-Agent** (`/Users/<toi>/Desktop/Mac-Agent.app`) dans Accessibilité **et** Enregistrement de l'écran

**Le modèle boucle sur la même action sans que rien ne change à l'écran** → la détection de changement d'écran est active (événement `no_change` + message au modèle), mais la qualité dépend beaucoup du modèle de vision. Essaie un modèle plus récent/plus gros :
```bash
ollama pull qwen3-vl:8b
export MAC_AGENT_MODEL=qwen3-vl:8b
```
puis relance. Avec `--confirm`, réponds `N` à une action inutile : l'agent proposera autre chose au lieu de s'arrêter.

**`{"type": "error", ..., "error": "réponse du modèle vide"}` en boucle** → le modèle est en mode « thinking » et renvoie son raisonnement dans `thinking` avec `content` vide. Corrigé : `"think": false` est envoyé à Ollama (+ repli sur `thinking`). Si ça persiste : `git pull` et réessaie.

**`erreur: appel au modèle échoué (... /api/chat): HTTP Error 400`** → l'historique envoyé à Ollama est devenu trop gros (captures PNG en base64). Corrigé depuis : les captures partent en JPEG allégé et une seule image est conservée dans l'historique. Si ça persiste : `git pull`, réduis la taille d'écran envoyée, ou essaie un modèle plus léger (`ollama pull qwen2.5vl:7b` puis `--model qwen2.5vl:7b`).

**Comment vérifier que l'agent voit bien l'écran** (permission Enregistrement d'écran) :
```bash
cd ~/Agent-Vibe && source .venv/bin/activate
python3 -c "from agent import screen; open('/tmp/test-ecran.png','wb').write(screen.capture_png_bytes())"
open /tmp/test-ecran.png
```
Si l'image montre ton écran, c'est bon. Sinon : Réglages Système → Confidentialité et sécurité → Enregistrement d'écran → coche Terminal.
Sinon, après chaque exécution, les fichiers `runs/<date>/step-XXX.png` contiennent exactement ce que l'agent a vu à chaque étape, et l'interface `--serve` affiche cette vue en direct.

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
