# Task 02 — Brief an AI to Write in My Voice (DBMS)

A small **prompt-engineering** project. It briefs a local AI model to **sit my
DBMS final exam and answer it the way I would** — my level, my style, my strengths
and weaknesses — so a professor reading my real paper next to the AI's paper would
believe the same student wrote both.

The point is **not** the best possible answers. It's to make the model write like
a **mid-tier, inconsistent human student**. The brief deliberately **caps and
de-tunes** the model. Resemblance beats correctness.

Runs fully on my own computer via **Ollama** — no API key, no internet, no cost.

---

## Table of contents
1. [Pipeline diagram](#1-pipeline-diagram)
2. [How it works](#2-how-it-works)
3. [Inside the brief (prompt structure)](#3-inside-the-brief-prompt-engineering-structure)
4. [Execution flow](#4-step-by-step-execution-flow)
5. [Project layout](#5-project-layout)
6. [Tech stack](#6-tech-stack)
7. [How to run (no API key)](#7-how-to-run-no-api-key)
8. [Troubleshooting](#8-troubleshooting)
9. [Optional: API version](#9-optional-api-version)
10. [What the AI would still get wrong about me](#10-what-the-ai-would-still-get-wrong-about-me)

---

## 1. Pipeline diagram

![Pipeline diagram](docs/pipeline.svg)

<details>
<summary>Text version</summary>

```
┌──────────────┐     ┌──────────────────┐
│   brief.md   │     │  questions.txt   │
│ (the BRIEF / │     │  (exam paper)    │
│  my persona) │     │                  │
└──────┬───────┘     └────────┬─────────┘
       │ system prompt         │ user message
       ▼                       ▼
   ┌─────────────────────────────────────┐
   │          sit_exam_local.py          │
   │  (builds the request, streams reply)│
   └──────────────────┬──────────────────┘
                       │  HTTP POST  (localhost:11434/api/chat)
                       ▼
   ┌─────────────────────────────────────┐
   │        Ollama  (local AI engine)    │
   │     model: llama3.1  — on MY PC     │
   │     no API key · offline · free     │
   └──────────────────┬──────────────────┘
                       │  streamed answer (token by token)
                       ▼
   ┌─────────────────────────────────────┐
   │  Terminal (live)  +  exam_answers.md │
   │  = exam written in MY voice          │
   └─────────────────────────────────────┘
```

</details>

---

## 2. How it works

```
        INPUT                    CONTROL LAYER                 OUTPUT
   ┌───────────────┐        ┌────────────────────┐      ┌──────────────┐
   │ exam questions│  ───▶  │  BRIEF as system    │ ───▶ │ answers that │
   │ (any DBMS Qs) │        │  prompt = "be ME":  │      │ look like a  │
   └───────────────┘        │  level, style,      │      │ mid-tier,    │
                            │  strengths, gaps,    │      │ inconsistent │
                            │  time-pressure tell  │      │ student      │
                            └────────────────────┘      └──────────────┘
            The brief deliberately CAPS and DE-TUNES the model.
            Goal = resemblance, not the best possible answers.
```

- **`brief.md`** becomes the **system prompt** — it tells the model *who to be*.
- **`questions.txt`** becomes the **user message** — the exam paper to answer.
- The model answers the paper constrained by the brief, so the output matches my
  level and style instead of being a perfect AI answer.

---

## 3. Inside the brief (prompt-engineering structure)

The brief is layered like a well-built prompt:

| # | Section | Purpose |
|---|---------|---------|
| 1 | ROLE | "You are me, sitting my DBMS exam" |
| 2 | LEVEL | mid-tier, inconsistent (calibration) |
| 3 | STYLE | bullets, short lines, CAPS keywords |
| 4 | STRENGTHS | SQL, normalization, ACID (let these shine) |
| 5 | WEAKNESSES | hard transaction theory, SQL edge cases (de-tune here) |
| 6 | BEHAVIOUR | runs short on time near the end (my "tell") |
| 7 | FEW-SHOT | 2 strong + 1 weak worked examples (sets the texture) |
| 8 | GUARDRAILS | don't sound like AI, don't fix my gaps |

---

## 4. Step-by-step execution flow

```
START
  │
  ├─ 1. read brief.md            → system prompt
  ├─ 2. read questions.txt       → user message
  ├─ 3. build chat request {system, user}
  ├─ 4. POST to local Ollama (http://localhost:11434/api/chat, stream=true)
  ├─ 5. Ollama runs llama3.1 on my machine
  ├─ 6. stream tokens back → print live to screen
  ├─ 7. join all tokens
  └─ 8. save to exam_answers.md
END
```

---

## 5. Project layout

```
dbms-exam-ai/
├── README.md
├── requirements.txt          # anthropic (only the API runner needs it)
├── prompts/
│   ├── brief.md              # the BRIEF / persona  -> system prompt (the deliverable)
│   └── questions.txt         # sample DBMS exam paper -> user message
├── src/
│   ├── server.py             # local web UI server (Ollama) — standard library only
│   ├── sit_exam_local.py     # local CLI runner (Ollama) — standard library only
│   └── sit_exam.py           # optional API runner (Anthropic, needs a key)
├── web/
│   ├── index.html           # the web UI
│   ├── style.css            # styling
│   └── app.js               # live-streaming front-end logic
└── output/
    └── exam_answers.md       # created after a run — the AI's exam in my voice
```

| Path | Role |
|------|------|
| `prompts/brief.md` | **The brief** — instruction set / persona. Used as the system prompt. The graded deliverable. |
| `prompts/questions.txt` | Sample DBMS exam paper (edit or replace with your real one). |
| `src/server.py` | **Web UI server (Ollama).** Standard library only — serves `web/` and streams answers live. |
| `src/sit_exam_local.py` | Local **CLI** runner (Ollama). Standard library only — nothing to pip install. |
| `src/sit_exam.py` | Optional runner using the Anthropic API (needs a key). |
| `web/` | The browser UI — edit the brief & questions, pick a model, watch the answer stream in. |
| `output/exam_answers.md` | Created after you run it — the AI's exam in my voice. |

---

## 6. Tech stack
- **Language:** Python 3 (standard library only — `urllib`, `json`, `argparse`, `http.server`)
- **AI runtime:** Ollama (local), model `llama3.1` (any pulled model works)
- **Web UI:** plain HTML/CSS/JS — no framework, no build step; live token streaming over Server-Sent Events
- **Interface:** Ollama REST API (`POST /api/chat`, streaming)
- **No API key, no internet, no cost** for the local route.

---

## 7. How to run (no API key)

**1. Install Ollama** — download and run the installer:
   https://ollama.com/download
   (After installing, Ollama runs in the background automatically.)

**2. Confirm it installed** — open a NEW terminal:
```powershell
ollama --version
```

**3. Download a model (one time, needs internet):**
```powershell
ollama pull llama3.1      # good default, ~4.7 GB, needs ~8 GB RAM
# or, for an older/smaller laptop:
ollama pull llama3.2      # ~2 GB, lighter
```

**4. Go to the project folder:**
```powershell
cd "C:\Users\SanpreetSingh\OneDrive\Desktop\Assignment\dbms-exam-ai"
```

**5a. Run the web UI (recommended):**
```powershell
python src/server.py
```
Then open **http://localhost:8000** in your browser. Edit the brief and questions
right in the page, pick a model from the dropdown (auto-detected from your pulled
Ollama models), and click **Sit the exam** — the answer streams in live and is
saved to `output/exam_answers.md`. (`Ctrl+Enter` runs it too.)

**5b. Or run it from the command line:**
```powershell
python src/sit_exam_local.py
# if you used the small model:
python src/sit_exam_local.py --model llama3.2
```

The answers stream to the screen and are saved to **`output/exam_answers.md`**.

Use your own paper:
```powershell
python src/sit_exam_local.py --questions my_paper.txt --out my_answers.md
```

**Tuning it to sound more like you:** everything that makes it "you" lives in
`prompts/brief.md`. Edit those sections (your real strengths, weaknesses, phrasing, exam
habits) and rerun. The more honest the brief, the closer the output.

---

## 8. Troubleshooting

| Message | Fix |
|--------|-----|
| `ollama` is not recognized | Close and reopen the terminal (or restart the PC) after installing. |
| `could not reach Ollama at http://localhost:11434` | Make sure Ollama is running. If not, run `ollama serve` in a separate window. |
| `Ollama error ... did you pull the model` | Run `ollama pull llama3.1` (or whatever `--model` you passed). |
| Very slow / laptop struggles | Use the smaller model: `--model llama3.2`. |
| `python` is not recognized | Install Python from python.org and tick "Add to PATH". |

---

## 9. Optional: API version

`src/sit_exam.py` does the same thing using the Anthropic API (`claude-opus-4-8`)
instead of a local model. It needs `pip install -r requirements.txt` and an
`ANTHROPIC_API_KEY` environment variable. Use the local version above if you want
to avoid keys and cost.

---

## 10. What the AI would still get wrong about me

Even with all of this, it can't predict *which* questions I'll happen to nail or
fumble on the actual day — that's mood, nerves, and what I revised last night, not
a rule. It can't reproduce the human messiness of a real script: crossings-out, a
re-attempted line, uneven handwriting, an arrow squeezed into the margin. My
mistakes come from pressure, not from a pattern, so they'll feel a little too
consistent. And it can't make the real-time judgment call of which question I'd
attempt first, or quietly skip.
