#!/bin/bash
set -euo pipefail

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "Ce script doit être exécuté sur macOS." >&2
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$REPO_ROOT/.venv"
if [[ ! -x "$VENV/bin/python" ]]; then
  echo "Environnement virtuel introuvable ($VENV)." >&2
  echo "Lance d'abord : cd '$REPO_ROOT' && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt" >&2
  exit 1
fi

ASSETS="$REPO_ROOT/assets"
TARGET="$HOME/Desktop"
if ! (touch "$TARGET/.mac-agent-wtest" 2>/dev/null && rm -f "$TARGET/.mac-agent-wtest"); then
  TARGET="$HOME/Applications"
  echo "Le Bureau est protégé par macOS (écriture refusée) : fichiers placés dans $TARGET" >&2
  echo "Pour les mettre sur le Bureau : Réglages Système → Confidentialité et sécurité → Accès aux fichiers et dossiers → Bureau → coche Terminal, puis Cmd+Q Terminal et relance ce script." >&2
fi
mkdir -p "$TARGET"

cat > "$TARGET/mac-agent.command" <<EOF
#!/bin/bash
cd "$REPO_ROOT"
source .venv/bin/activate
read -rp "Objectif de l'agent : " goal
python -m agent "\$goal" --confirm
echo "Terminé. Appuie sur Entrée pour fermer."
read -r
EOF
chmod +x "$TARGET/mac-agent.command"
echo "Raccourci CLI créé : $TARGET/mac-agent.command"

if ! command -v osacompile >/dev/null 2>&1 || ! command -v iconutil >/dev/null 2>&1; then
  echo "osacompile/iconutil absents : app .app non créée (installe les outils en ligne de commande Xcode)." >&2
  echo "Tu peux définir l'icône du .command manuellement via Finder > Lire les informations." >&2
  exit 0
fi

WORK="$(mktemp -d)"
ICONSET="$WORK/AppIcon.iconset"
mkdir -p "$ICONSET"
for size in 16 32 128 256 512; do
  cp "$ASSETS/icon_${size}x${size}.png" "$ICONSET/icon_${size}x${size}.png"
  cp "$ASSETS/icon_$((size * 2))x$((size * 2)).png" "$ICONSET/icon_${size}x${size}@2x.png"
done
iconutil -c icns "$ICONSET" -o "$WORK/AppIcon.icns"

cat > "$WORK/launcher.applescript" <<EOF
on run
	do shell script "bash '$REPO_ROOT/scripts/serve-and-open.sh'"
end run
EOF

APP="$TARGET/Mac-Agent.app"
rm -rf "$APP"
osacompile -o "$APP" "$WORK/launcher.applescript"
cp "$WORK/AppIcon.icns" "$APP/Contents/Resources/applet.icns"
cat > "$APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleExecutable</key>
	<string>Mac-Agent</string>
	<key>CFBundleIconFile</key>
	<string>applet</string>
	<key>CFBundleIdentifier</key>
	<string>local.macagent</string>
	<key>CFBundleName</key>
	<string>Mac-Agent</string>
	<key>CFBundlePackageType</key>
	<string>APPL</string>
	<key>CFBundleVersion</key>
	<string>1.0</string>
	<key>NSHighResolutionCapable</key>
	<true/>
</dict>
</plist>
EOF

echo "App créée avec le logo : $APP"
echo "Double-clique dessus pour lancer l'agent (l'interface s'ouvre dans Safari)."
echo "Glisse-la dans le Dock ou dans Applications pour un accès permanent."
