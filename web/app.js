"use strict";

const $ = (sel) => document.querySelector(sel);

const els = {
  brief: $("#brief"),
  questions: $("#questions"),
  tabs: document.querySelectorAll(".tab"),
  saveBtn: $("#save-btn"),
  runBtn: $("#run-btn"),
  stopBtn: $("#stop-btn"),
  answer: $("#answer"),
  charCount: $("#char-count"),
  copyBtn: $("#copy-btn"),
  model: $("#model-select"),
  status: $("#ollama-status"),
  toast: $("#toast"),
};

let runController = null;

/* ---------- toast ---------- */
let toastTimer = null;
function toast(msg, kind = "") {
  els.toast.textContent = msg;
  els.toast.className = `toast show ${kind}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { els.toast.className = "toast"; }, 2600);
}

/* ---------- tabs ---------- */
els.tabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    els.tabs.forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    const which = tab.dataset.tab;
    els.brief.classList.toggle("hidden", which !== "brief");
    els.questions.classList.toggle("hidden", which !== "questions");
  });
});

/* ---------- initial load ---------- */
async function loadFiles() {
  try {
    const res = await fetch("/api/files");
    const data = await res.json();
    els.brief.value = data.brief || "";
    els.questions.value = data.questions || "";
  } catch {
    toast("Could not load brief/questions from disk.", "bad");
  }
}

async function loadModels() {
  try {
    const res = await fetch("/api/models");
    const { models } = await res.json();
    if (models && models.length) {
      els.model.innerHTML = models
        .map((m) => `<option value="${m}">${m}</option>`)
        .join("");
      setStatus("online", `Ollama · ${models.length} model${models.length > 1 ? "s" : ""}`);
    } else {
      setStatus("offline", "Ollama offline");
    }
  } catch {
    setStatus("offline", "Ollama offline");
  }
}

function setStatus(state, label) {
  els.status.className = `status-pill ${state}`;
  els.status.innerHTML = `<span class="dot"></span> ${label}`;
}

/* ---------- save ---------- */
els.saveBtn.addEventListener("click", async () => {
  try {
    await fetch("/api/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ brief: els.brief.value, questions: els.questions.value }),
    });
    toast("Saved to prompts/", "ok");
  } catch {
    toast("Save failed.", "bad");
  }
});

/* ---------- copy ---------- */
els.copyBtn.addEventListener("click", async () => {
  await navigator.clipboard.writeText(els.answer.textContent);
  toast("Answer sheet copied.", "ok");
});

/* ---------- run (SSE-over-fetch streaming) ---------- */
els.runBtn.addEventListener("click", runExam);
els.stopBtn.addEventListener("click", () => {
  if (runController) runController.abort();
});

function setRunning(on) {
  els.runBtn.classList.toggle("running", on);
  els.runBtn.disabled = on;
  els.stopBtn.classList.toggle("hidden", !on);
  els.runBtn.querySelector(".run-label").textContent = on ? "Writing…" : "Sit the exam";
}

async function runExam() {
  if (!els.brief.value.trim() || !els.questions.value.trim()) {
    toast("Brief and questions can't be empty.", "bad");
    return;
  }

  setRunning(true);
  els.answer.classList.remove("error");
  els.answer.classList.add("streaming");
  els.answer.textContent = "";
  els.charCount.textContent = "0 chars";
  els.copyBtn.disabled = true;

  runController = new AbortController();
  let full = "";

  try {
    const res = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model: els.model.value,
        brief: els.brief.value,
        questions: els.questions.value,
      }),
      signal: runController.signal,
    });

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      // SSE frames are separated by a blank line.
      const frames = buffer.split("\n\n");
      buffer = frames.pop();

      for (const frame of frames) {
        const line = frame.replace(/^data:\s?/, "").trim();
        if (!line) continue;
        const evt = JSON.parse(line);

        if (evt.type === "chunk") {
          full += evt.text;
          els.answer.textContent = full;
          els.charCount.textContent = `${full.length} chars`;
          const nearBottom =
            els.answer.scrollHeight - els.answer.scrollTop - els.answer.clientHeight < 80;
          if (nearBottom) els.answer.scrollTop = els.answer.scrollHeight;
        } else if (evt.type === "error") {
          showError(evt.message);
          return;
        } else if (evt.type === "done") {
          els.copyBtn.disabled = full.length === 0;
          els.charCount.textContent = `${evt.chars} chars · saved`;
          toast("Done — saved to output/exam_answers.md", "ok");
        }
      }
    }
  } catch (err) {
    if (err.name === "AbortError") {
      toast("Stopped.", "");
    } else {
      showError("Connection lost. Is the server still running?");
    }
  } finally {
    els.answer.classList.remove("streaming");
    setRunning(false);
    runController = null;
  }
}

function showError(message) {
  els.answer.classList.remove("streaming");
  els.answer.classList.add("error");
  els.answer.textContent = "⚠  " + message;
  els.copyBtn.disabled = true;
  toast("Run failed.", "bad");
}

/* ---------- keyboard: Ctrl/Cmd+Enter to run ---------- */
document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && !els.runBtn.disabled) {
    runExam();
  }
});

/* ---------- boot ---------- */
loadFiles();
loadModels();
