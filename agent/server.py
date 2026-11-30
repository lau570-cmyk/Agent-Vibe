import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .llm import build_llm
from .loop import Agent
from .policy import Policy

PAGE = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>mac-agent (local)</title>
<style>
body{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;background:#111;color:#eee}
img{max-width:100%;border:1px solid #444;border-radius:8px;background:#000}
#log{font-family:monospace;font-size:12px;white-space:pre-wrap;background:#000;padding:1rem;border-radius:8px;max-height:320px;overflow:auto}
input,button{font-size:16px;padding:.5rem;margin:.25rem 0}
</style>
</head>
<body>
<h1>mac-agent — interface locale</h1>
<form id="f"><input id="goal" size="60" placeholder="Objectif…"><button type="submit">Lancer</button></form>
<p>Statut : <span id="status">…</span></p>
<img id="shot" alt="capture d'écran de l'agent">
<div id="log"></div>
<script>
const token="__TOKEN__";
const status=document.getElementById('status'),log=document.getElementById('log'),shot=document.getElementById('shot');
document.getElementById('f').onsubmit=async e=>{
  e.preventDefault();
  await fetch('/goal?token='+token,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({goal:document.getElementById('goal').value})});
};
async function poll(){
  try{
    const r=await fetch('/status?token='+token);
    const s=await r.json();
    status.textContent=s.running?'en cours…':'arrêté';
    log.textContent=s.history.map(h=>JSON.stringify(h)).join('\\n');
    log.scrollTop=log.scrollHeight;
    shot.src='/screenshot.png?token='+token+'&t='+Date.now();
  }catch(e){}
  setTimeout(poll,2000);
}
poll();
</script>
</body>
</html>
"""


class AgentState:
    def __init__(self):
        self.lock = threading.Lock()
        self.running = False
        self.history = []
        self.run_dir = None


def _latest_screenshot(run_dir):
    if not run_dir or not os.path.isdir(run_dir):
        return None
    shots = sorted(f for f in os.listdir(run_dir) if f.startswith("step-") and f.endswith(".png"))
    if not shots:
        return None
    return os.path.join(run_dir, shots[-1])


def serve(args):
    token = secrets.token_urlsafe(24)
    state = AgentState()
    print(f"Interface locale uniquement: http://127.0.0.1:{args.port}/?token={token}")
    print("Ctrl+C pour arrêter.")

    def on_event(event):
        with state.lock:
            state.history.append(event)

    class Handler(BaseHTTPRequestHandler):
        def _authorized(self, query):
            return (
                query.get("token", [None])[0] == token
                or self.headers.get("Authorization") == f"Bearer {token}"
            )

        def _send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

        def do_GET(self):
            parsed = urlparse(self.path)
            q = parse_qs(parsed.query)
            if not self._authorized(q):
                return self._send(403, b"jeton invalide")
            if parsed.path == "/":
                return self._send(200, PAGE.replace("__TOKEN__", token).encode(), "text/html; charset=utf-8")
            if parsed.path == "/status":
                with state.lock:
                    payload = {"running": state.running, "history": state.history}
                return self._send(200, json.dumps(payload, ensure_ascii=False).encode(), "application/json")
            if parsed.path == "/screenshot.png":
                path = _latest_screenshot(state.run_dir)
                if not path:
                    return self._send(404, b"pas encore de capture")
                with open(path, "rb") as f:
                    return self._send(200, f.read(), "image/png")
            return self._send(404, b"introuvable")

        def do_POST(self):
            parsed = urlparse(self.path)
            q = parse_qs(parsed.query)
            if not self._authorized(q):
                return self._send(403, b"jeton invalide")
            if parsed.path != "/goal":
                return self._send(404, b"introuvable")
            length = int(self.headers.get("Content-Length", 0))
            try:
                goal = json.loads(self.rfile.read(length).decode("utf-8"))["goal"]
                if not isinstance(goal, str) or not goal.strip():
                    raise ValueError
            except Exception:
                return self._send(400, b'{"goal": "requis"}', "application/json")
            with state.lock:
                if state.running:
                    return self._send(409, "agent déjà en cours".encode(), "application/json")
                state.running = True
                state.history = []

            def work():
                try:
                    run_dir = os.path.join("runs", time.strftime("%Y%m%d-%H%M%S"))
                    state.run_dir = run_dir
                    llm = build_llm(args.provider, model=args.model)
                    agent = Agent(
                        llm,
                        max_steps=args.max_steps,
                        policy=Policy(),
                        run_dir=run_dir,
                        event_callback=on_event,
                        log=lambda *a: None,
                    )
                    agent.run(goal)
                except Exception as e:
                    on_event({"type": "error", "error": str(e)})
                finally:
                    with state.lock:
                        state.running = False

            threading.Thread(target=work, daemon=True).start()
            return self._send(200, b'{"ok": true}', "application/json")

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
