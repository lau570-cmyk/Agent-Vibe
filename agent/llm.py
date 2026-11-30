import json
import os
import urllib.error
import urllib.request


class LLMError(Exception):
    pass


def _post_json(url, payload, headers=None, timeout=180):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json", **(headers or {})}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise LLMError(f"HTTP {e.code} depuis {url}: {body[:500]}")
    except Exception as e:
        raise LLMError(f"appel au modèle échoué ({url}): {e}")


class OllamaLLM:
    name = "ollama"

    def __init__(self, model=None, base_url=None):
        self.model = model or os.environ.get("MAC_AGENT_MODEL", "qwen3-vl:8b")
        self.base_url = (base_url or os.environ.get("MAC_AGENT_BASE_URL", "http://127.0.0.1:11434")).rstrip("/")

    def _messages(self, messages):
        out = []
        for m in messages:
            if m.get("image"):
                out.append({"role": m["role"], "content": m.get("text", ""), "images": [m["image"]]})
            else:
                out.append({"role": m["role"], "content": m.get("text", "")})
        return out

    def chat(self, messages):
        payload = {
            "model": self.model,
            "messages": self._messages(messages),
            "stream": False,
            "think": False,
            "options": {"temperature": 0.2},
        }
        data = _post_json(f"{self.base_url}/api/chat", payload)
        try:
            msg = data["message"]
        except (KeyError, TypeError):
            raise LLMError(f"réponse Ollama inattendue: {data}")
        content = (msg.get("content") or "").strip()
        if not content and msg.get("thinking"):
            content = msg["thinking"].strip()
        if not content:
            raise LLMError("réponse vide du modèle")
        return content


class OpenAICompatLLM:
    name = "openai"

    def __init__(self, model=None, base_url=None, api_key=None):
        self.model = model or os.environ.get("MAC_AGENT_MODEL", "gpt-4o")
        self.base_url = (base_url or os.environ.get("MAC_AGENT_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.api_key = api_key or os.environ.get("MAC_AGENT_API_KEY") or os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            raise LLMError("clé API manquante: définis MAC_AGENT_API_KEY ou OPENAI_API_KEY")

    def _messages(self, messages):
        out = []
        for m in messages:
            if m.get("image"):
                content = [
                    {"type": "text", "text": m.get("text", "")},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{m['image']}"},
                    },
                ]
                out.append({"role": m["role"], "content": content})
            else:
                out.append({"role": m["role"], "content": m.get("text", "")})
        return out

    def chat(self, messages):
        payload = {"model": self.model, "messages": self._messages(messages), "temperature": 0.2}
        data = _post_json(
            f"{self.base_url}/chat/completions",
            payload,
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise LLMError(f"réponse inattendue du fournisseur: {data}")


def build_llm(provider=None, model=None):
    provider = (provider or os.environ.get("MAC_AGENT_PROVIDER", "ollama")).lower()
    if provider == "ollama":
        return OllamaLLM(model=model)
    if provider in ("openai", "openai-compat"):
        return OpenAICompatLLM(model=model)
    raise LLMError(f"provider inconnu: {provider} (attendu: ollama ou openai)")
