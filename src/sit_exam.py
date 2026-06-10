"""
sit_exam.py — Brief an AI (Anthropic API) to sit my DBMS final exam in my voice.

This is the API version. If you don't want an API key, use sit_exam_local.py
(Ollama) instead — it runs on your own machine for free.

  - brief.md      -> the BRIEF / persona -> used as the SYSTEM prompt.
  - questions.txt -> the exam paper       -> sent as the USER message.

Run:
    pip install anthropic
    set ANTHROPIC_API_KEY, then:  python sit_exam.py
"""

import argparse
import os
import sys
from pathlib import Path

import anthropic

MODEL = "claude-opus-4-8"
ROOT = Path(__file__).resolve().parent.parent


def load_text(path: Path) -> str:
    if not path.exists():
        sys.exit(f"File not found: {path}")
    return path.read_text(encoding="utf-8").strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Make Claude sit my DBMS exam in my voice.")
    parser.add_argument("--brief", default=str(ROOT / "prompts" / "brief.md"))
    parser.add_argument("--questions", default=str(ROOT / "prompts" / "questions.txt"))
    parser.add_argument("--out", default=str(ROOT / "output" / "exam_answers.md"))
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set the ANTHROPIC_API_KEY environment variable first, "
                 "or use sit_exam_local.py (Ollama) for a no-key local run.")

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

    client = anthropic.Anthropic()
    print(f"Model: {MODEL}\nWriting the exam in your voice...\n" + "-" * 60)

    parts: list[str] = []
    with client.messages.stream(
        model=MODEL,
        max_tokens=8000,
        thinking={"type": "adaptive"},
        system=brief,
        messages=[{"role": "user", "content": user_message}],
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)
            parts.append(text)
        final = stream.get_final_message()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("".join(parts), encoding="utf-8")
    print("\n" + "-" * 60)
    print(f"Saved answer sheet -> {args.out}")
    print(f"Tokens: in={final.usage.input_tokens}, out={final.usage.output_tokens}")


if __name__ == "__main__":
    main()
