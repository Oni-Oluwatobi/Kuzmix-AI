"""Optional local LLM backend — completely offline, free, no API keys.

Two ways to run a local model:

1. Ollama (recommended, easiest)
     install from https://ollama.com  ->  `ollama pull qwen2.5:3b`
     The desktop app detects a running Ollama on http://127.0.0.1:11434.
2. llama-cpp-python + a GGUF file (e.g. Qwen2.5-3B-Instruct-Q4_K_M.gguf)
     `pip install llama-cpp-python`
     Profile -> AI Model -> Choose GGUF model...

When neither is available the app keeps using its own retrieval engine.
Nothing here sends data off the machine: Ollama is localhost only.
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

OLLAMA = "http://127.0.0.1:11434"
SYSTEM = (
    "You are Kuzmix AI, a helpful offline assistant on the user's computer. "
    "Answer clearly and concisely. Use the supplied context when it is relevant; "
    "say so plainly when you are unsure instead of inventing facts."
)


def ollama_models(timeout: float = 1.5) -> list[str]:
    try:
        req = urllib.request.Request(f"{OLLAMA}/api/tags")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read(200_000).decode("utf-8", "replace"))
        return [m.get("name", "") for m in data.get("models", []) if m.get("name")]
    except Exception:
        return []


def _ollama_chat(model: str, question: str, context: str, timeout: float = 120) -> str | None:
    payload = {
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Context:\n{context[:6000]}\n\nQuestion: {question}"},
        ],
    }
    try:
        req = urllib.request.Request(
            f"{OLLAMA}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read(500_000).decode("utf-8", "replace"))
        return (data.get("message", {}) or {}).get("content", "").strip() or None
    except Exception:
        return None


class LocalLLM:
    """Thin wrapper over Ollama or llama-cpp-python."""

    def __init__(self, gguf_path: str | None = None):
        self.gguf_path = gguf_path if gguf_path and Path(gguf_path).exists() else None
        self.ollama_model: str | None = None
        self._llama = None
        self.backend = "none"
        self.note = ""
        self._detect()

    def _detect(self) -> None:
        models = ollama_models()
        if models:
            self.ollama_model = models[0]
            self.backend = "ollama"
            self.note = f"Ollama · {self.ollama_model}"
            return
        if self.gguf_path:
            try:
                from llama_cpp import Llama  # type: ignore
                self._llama = Llama(model_path=self.gguf_path, n_ctx=2048, n_threads=4, verbose=False)
                self.backend = "gguf"
                self.note = f"GGUF · {Path(self.gguf_path).name}"
            except Exception as exc:
                self.note = f"GGUF selected but llama-cpp-python is not available ({exc.__class__.__name__})."
        if self.backend == "none" and not self.note:
            self.note = "No local model detected."

    @property
    def available(self) -> bool:
        return self.backend != "none"

    def answer(self, question: str, context: str) -> str | None:
        if self.backend == "ollama" and self.ollama_model:
            return _ollama_chat(self.ollama_model, question, context)
        if self.backend == "gguf" and self._llama is not None:
            try:
                out = self._llama.create_chat_completion(
                    messages=[
                        {"role": "system", "content": SYSTEM},
                        {"role": "user", "content": f"Context:\n{context[:6000]}\n\nQuestion: {question}"},
                    ],
                    max_tokens=400,
                    temperature=0.4,
                )
                return out["choices"][0]["message"]["content"].strip()
            except Exception:
                return None
        return None

    def close(self) -> None:
        self._llama = None
