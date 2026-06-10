"""
sit_exam_local.py — Brief a LOCAL AI to sit my DBMS final exam in my voice.

Same idea as sit_exam.py, but it runs entirely on your own computer using
**Ollama** — no API key, no internet, no cost.

  - brief.md      -> the BRIEF / persona  -> used as the SYSTEM prompt.
  - questions.txt -> the exam paper        -> sent as the USER message.
  - A local model (e.g. llama3.1) answers the paper *as me*.

This file uses only the Python standard library, so there is nothing to pip install.

-------------------------------------------------------------------------------
ONE-TIME SETUP
  1. Install Ollama:  https://ollama.com/download  (run the installer)
  2. Download a model (in a terminal):
         ollama pull llama3.1        (good default, ~4.7 GB, needs ~8 GB RAM)
     or, for a smaller/older laptop:
         ollama pull llama3.2        (~2 GB, lighter)
  3. Make sure Ollama is running (the installer runs it in the background;
     you can also just run `ollama serve`).

RUN
     python sit_exam_local.py
     python sit_exam_local.py --model llama3.2 --questions questions.txt
-------------------------------------------------------------------------------
"""

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_MODEL = "llama3.1"
OLLAMA_URL = "http://localhost:11434/api/chat"
ROOT = Path(__file__).resolve().parent.parent


def load_text(path: Path) -> str:
    if not path.exists():
        sys.exit(f"File not found: {path}")
    return path.read_text(encoding="utf-8").strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Make a LOCAL model sit my DBMS exam in my voice.")
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help=f"Ollama model name (default: {DEFAULT_MODEL}). Must be pulled first.")
    parser.add_argument("--brief", default=str(ROOT / "prompts" / "brief.md"),
                        help="Path to the brief / persona file (becomes the system prompt).")
    parser.add_argument("--questions", default=str(ROOT / "prompts" / "questions.txt"),
                        help="Path to the exam questions file.")
    parser.add_argument("--out", default=str(ROOT / "output" / "exam_answers.md"),
                        help="Where to save the generated answer sheet.")
    args = parser.parse_args()

    brief = load_text(Path(args.brief))
    questions = load_text(Path(args.questions))

    user_message = (
        "Here is my DBMS final exam paper. Answer every question the way *I* would, "
        "following the brief exactly — my level, my style, my strengths and weaknesses, "
        "and let the paper run a bit short on time near the end. Number the answers to "
        "match the questions.\n\n"
        "=== EXAM PAPER ===\n"
        f"{questions}\n"
        "=== END OF PAPER ==="
    )

    payload = {
        "model": args.model,
        "stream": True,
        "messages": [
            {"role": "system", "content": brief},
            {"role": "user", "content": user_message},
        ],
    }

    print(f"Model: {args.model} (local / Ollama)")
    print(f"Brief: {args.brief}")
    print(f"Paper: {args.questions}")
    print("-" * 60)
    print("Writing the exam in your voice...\n")

    req = urllib.request.Request(
        OLLAMA_URL,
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
                    sys.exit(f"\nOllama error: {obj['error']}\n"
                             f"Did you pull the model?  ->  ollama pull {args.model}")
                chunk = obj.get("message", {}).get("content", "")
                if chunk:
                    print(chunk, end="", flush=True)
                    parts.append(chunk)
                if obj.get("done"):
                    break
    except urllib.error.URLError:
        sys.exit(
            "\nERROR: could not reach Ollama at http://localhost:11434\n"
            "Fix: install Ollama (https://ollama.com/download), then make sure it is "
            "running (`ollama serve`) and the model is pulled (`ollama pull "
            f"{args.model}`)."
        )

    answer_sheet = "".join(parts)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(answer_sheet, encoding="utf-8")

    print("\n" + "-" * 60)
    print(f"Saved answer sheet -> {args.out}")


if __name__ == "__main__":
    main()
