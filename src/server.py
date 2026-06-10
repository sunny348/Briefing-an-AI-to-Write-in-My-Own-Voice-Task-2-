"""
server.py — A tiny local web UI for the DBMS Exam AI project.

Standard library only (no pip install), matching sit_exam_local.py. It serves a
single-page app and streams the model's answer live to the browser.

  - GET  /                  -> the web UI (web/index.html)
  - GET  /static/<file>     -> CSS / JS assets
  - GET  /api/files         -> current brief.md + questions.txt
  - POST /api/save          -> save brief + questions back to disk
  - POST /api/run           -> stream the exam answer (Server-Sent Events)
  - GET  /api/models        -> list locally-pulled Ollama models

Run:
    python src/server.py
    python src/server.py --port 8000

Then open http://localhost:8000 in your browser.
"""

import argparse
import json
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
PROMPTS_DIR = ROOT / "prompts"
OUTPUT_DIR = ROOT / "output"

BRIEF_PATH = PROMPTS_DIR / "brief.md"
QUESTIONS_PATH = PROMPTS_DIR / "questions.txt"
OUTPUT_PATH = OUTPUT_DIR / "exam_answers.md"

OLLAMA_BASE = "http://localhost:11434"
OLLAMA_CHAT = f"{OLLAMA_BASE}/api/chat"
OLLAMA_TAGS = f"{OLLAMA_BASE}/api/tags"

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
}


def build_user_message(questions: str) -> str:
    return (
        "Here is my DBMS final exam paper. Answer every question the way *I* would, "
        "following the brief exactly — my level, my style, my strengths and weaknesses, "
        "and let the paper run a bit short on time near the end. Number the answers to "
        "match the questions.\n\n"
        "=== EXAM PAPER ===\n"
        f"{questions}\n"
        "=== END OF PAPER ==="
    )


class Handler(BaseHTTPRequestHandler):
    # Quieter logging — one tidy line per request.
    def log_message(self, fmt, *args):
        sys.stderr.write(f"  {self.command} {self.path}\n")

    # ----- helpers ---------------------------------------------------------
    def _send_json(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path):
        if not path.exists() or not path.is_file():
            self.send_error(404, "Not found")
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", CONTENT_TYPES.get(path.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if not length:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}

    def _sse_open(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

    def _sse_send(self, obj) -> bool:
        """Push one SSE event. Returns False if the client has gone away."""
        try:
            self.wfile.write(f"data: {json.dumps(obj)}\n\n".encode("utf-8"))
            self.wfile.flush()
            return True
        except (BrokenPipeError, ConnectionResetError):
            return False

    # ----- routing ---------------------------------------------------------
    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self._send_file(WEB_DIR / "index.html")
        elif self.path.startswith("/static/"):
            name = self.path[len("/static/"):].split("?", 1)[0]
            self._send_file(WEB_DIR / Path(name).name)
        elif self.path == "/api/files":
            self._send_json({
                "brief": _read_or_empty(BRIEF_PATH),
                "questions": _read_or_empty(QUESTIONS_PATH),
            })
        elif self.path == "/api/models":
            self._send_json({"models": list_ollama_models()})
        else:
            self.send_error(404, "Not found")

    def do_POST(self):
        if self.path == "/api/save":
            data = self._read_body()
            PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
            if "brief" in data:
                BRIEF_PATH.write_text(data["brief"], encoding="utf-8")
            if "questions" in data:
                QUESTIONS_PATH.write_text(data["questions"], encoding="utf-8")
            self._send_json({"ok": True})
        elif self.path == "/api/run":
            self.handle_run(self._read_body())
        else:
            self.send_error(404, "Not found")

    # ----- the streaming run -----------------------------------------------
    def handle_run(self, data: dict):
        model = (data.get("model") or "llama3.1").strip()
        brief = data.get("brief") or _read_or_empty(BRIEF_PATH)
        questions = data.get("questions") or _read_or_empty(QUESTIONS_PATH)

        self._sse_open()

        if not brief.strip() or not questions.strip():
            self._sse_send({"type": "error", "message": "Brief and questions must not be empty."})
            return

        payload = {
            "model": model,
            "stream": True,
            "messages": [
                {"role": "system", "content": brief},
                {"role": "user", "content": build_user_message(questions)},
            ],
        }
        req = urllib.request.Request(
            OLLAMA_CHAT,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )

        parts: list[str] = []
        try:
            with urllib.request.urlopen(req) as resp:
                for raw_line in resp:
                    line = raw_line.decode("utf-8").strip()
                    if not line:
                        continue
                    obj = json.loads(line)
                    if "error" in obj:
                        self._sse_send({
                            "type": "error",
                            "message": f"Ollama: {obj['error']}. Try: ollama pull {model}",
                        })
                        return
                    chunk = obj.get("message", {}).get("content", "")
                    if chunk:
                        parts.append(chunk)
                        if not self._sse_send({"type": "chunk", "text": chunk}):
                            return  # client disconnected
                    if obj.get("done"):
                        break
        except urllib.error.URLError:
            self._sse_send({
                "type": "error",
                "message": ("Could not reach Ollama at localhost:11434. "
                            "Make sure it is running (ollama serve) and the model is pulled."),
            })
            return

        answer = "".join(parts)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        OUTPUT_PATH.write_text(answer, encoding="utf-8")
        self._sse_send({"type": "done", "saved": str(OUTPUT_PATH), "chars": len(answer)})


class QuietThreadingHTTPServer(ThreadingHTTPServer):
    """Like ThreadingHTTPServer, but doesn't dump a traceback when a client
    disconnects mid-stream (e.g. the browser's Stop button)."""

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


def _read_or_empty(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def list_ollama_models() -> list[str]:
    try:
        with urllib.request.urlopen(OLLAMA_TAGS, timeout=2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return sorted(m.get("name", "") for m in data.get("models", []) if m.get("name"))
    except Exception:
        return []


def main() -> None:
    parser = argparse.ArgumentParser(description="Local web UI for the DBMS Exam AI.")
    parser.add_argument("--port", type=int, default=8000, help="Port to serve on (default: 8000).")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1).")
    args = parser.parse_args()

    server = QuietThreadingHTTPServer((args.host, args.port), Handler)
    url = f"http://{args.host}:{args.port}"
    print("=" * 60)
    print("  DBMS Exam AI — web UI")
    print(f"  Open:  {url}")
    print("  Stop:  Ctrl+C")
    print("=" * 60)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.shutdown()


if __name__ == "__main__":
    main()
