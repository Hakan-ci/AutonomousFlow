"""AutonomousFlow MVP server: Python standard library only, no installs needed.

Run:  python3 server.py   →  http://127.0.0.1:8000
"""
import base64
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from af.engine import Engine
from af.openai_client import OpenAIClient

STATIC = Path(__file__).resolve().parent / "static"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".json": "application/json"}
ai = OpenAIClient()
engine = Engine(ai=ai)
MAX_BODY = 15 * 1024 * 1024


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body: bytes, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/state":
            return self._json(engine.state())
        f = (STATIC / (path.lstrip("/") or "index.html")).resolve()
        if STATIC not in f.parents or not f.is_file():
            return self._send(404, b"not found", "text/plain")
        self._send(200, f.read_bytes(), TYPES.get(f.suffix, "application/octet-stream"))

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._json({"error": "too large"}, 413)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return self._json({"error": "bad json"}, 400)
        if self.path == "/api/message":
            engine.handle_message(body.get("pane"), body.get("text"), bool(body.get("voice")))
        elif self.path == "/api/document":
            engine.handle_document(body.get("kind"))
        elif self.path == "/api/photo":
            engine.handle_photo(body.get("image") or "", body.get("thumb"))
        elif self.path == "/api/voice":
            header, _, b64 = (body.get("audio") or "").partition(",")
            mime = header[5:].split(";")[0] if header.startswith("data:") else "audio/webm"
            try:
                audio = base64.b64decode(b64)
            except ValueError:
                return self._json({"error": "bad audio"}, 400)
            engine.handle_voice(body.get("pane") or "merchant", audio, mime)
        elif self.path == "/api/reset":
            engine.reset()
        else:
            return self._json({"error": "not found"}, 404)
        self._json({"ok": True})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"AutonomousFlow MVP → http://127.0.0.1:{port}", flush=True)
    if ai.live:
        print(f"OpenAI: AÇIK · sohbet/görsel={ai.model} · ses={ai.stt_model or 'yok'}", flush=True)
    else:
        print(f"OpenAI: KAPALI ({ai.error}) → yalnızca örnek belgeler ve kural tabanlı dil anlama", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
