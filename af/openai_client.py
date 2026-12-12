"""Minimal OpenAI REST client (standard library only, no `pip install`).

Key: OPENAI_API_KEY env var, or a line `OPENAI_API_KEY=...` in ./.env (git-ignored).
Models: OPENAI_MODEL / OPENAI_STT_MODEL override; otherwise the first available from the
preference lists below is chosen at startup by querying /v1/models.
"""
import json
import os
import re
import urllib.error
import urllib.request
import uuid

from .db import ROOT

CHAT_PREF = ["gpt-4.1", "gpt-4o", "gpt-4.1-mini", "gpt-5-mini", "gpt-5", "gpt-4o-mini"]
STT_PREF = ["gpt-4o-transcribe", "gpt-4o-mini-transcribe", "whisper-1"]


def _load_env(name):
    if os.environ.get(name):
        return os.environ[name].strip()
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith(f"{name}="):
                return line.split("=", 1)[1].strip().strip('"').strip("'") or None
    return None


class OpenAIClient:
    BASE = "https://api.openai.com/v1"

    def __init__(self):
        self.key = _load_env("OPENAI_API_KEY")
        self.model = _load_env("OPENAI_MODEL")
        self.stt_model = _load_env("OPENAI_STT_MODEL")
        self.error = None if self.key else "OPENAI_API_KEY yok"
        if self.key:
            self._pick_models()

    @property
    def live(self):
        return bool(self.key and self.model)

    def _req(self, path, data=None, headers=None, timeout=90):
        h = {"Authorization": f"Bearer {self.key}", **(headers or {})}
        req = urllib.request.Request(self.BASE + path, data=data, headers=h,
                                     method="POST" if data is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"OpenAI {e.code}: {e.read()[:300].decode('utf-8', 'replace')}") from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"OpenAI bağlantı hatası: {e.reason}") from None

    def _pick_models(self):
        try:
            ids = {m["id"] for m in self._req("/models", timeout=15)["data"]}
        except Exception as e:  # noqa: BLE001 - startup must not crash; we fall back to offline mode
            self.error, self.model = str(e), None
            return
        if not self.model:
            self.model = next((m for m in CHAT_PREF if m in ids), None)
            if not self.model:  # newer naming: pick a plain gpt-N(-mini) chat model
                cands = sorted((i for i in ids if re.fullmatch(r"gpt-\d+(\.\d+)?(o)?(-mini)?", i)), reverse=True)
                self.model = cands[0] if cands else None
        if not self.stt_model:
            self.stt_model = next((m for m in STT_PREF if m in ids), None)
        if not self.model:
            self.error = "Uygun sohbet modeli bulunamadı; OPENAI_MODEL ayarlayın"

    def chat_json(self, messages, timeout=90) -> dict:
        body = {"model": self.model, "messages": messages, "response_format": {"type": "json_object"}}
        r = self._req("/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}, timeout)
        return json.loads(r["choices"][0]["message"]["content"])

    def transcribe(self, audio: bytes, mime: str) -> str:
        if not self.stt_model:
            raise RuntimeError("Ses modeli yok (OPENAI_STT_MODEL)")
        ext = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/mpeg": "mp3",
               "audio/wav": "wav", "audio/x-m4a": "m4a"}.get(mime, "webm")
        b = uuid.uuid4().hex
        parts = []
        for name, val in (("model", self.stt_model), ("language", "tr")):
            parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{val}\r\n'.encode())
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="not.{ext}"\r\n'
                     f"Content-Type: {mime}\r\n\r\n".encode() + audio + b"\r\n")
        parts.append(f"--{b}--\r\n".encode())
        r = self._req("/audio/transcriptions", b"".join(parts), {"Content-Type": f"multipart/form-data; boundary={b}"})
        return r["text"].strip()
