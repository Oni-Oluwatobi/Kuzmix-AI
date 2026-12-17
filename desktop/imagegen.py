"""Offline image generation for the Kuzmix AI desktop app.

Uses stable-diffusion.cpp's `sd-cli.exe` (bundled) with a user-chosen GGUF /
safetensors model. Everything runs on the local CPU — no network, no keys.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path

from PySide6.QtCore import QThread, Signal

APP_DIR = Path(os.environ.get("KUZMIX_APP_DIR", Path(os.environ.get("APPDATA", Path.home())) / "KuzmixAI"))
MODELS_DIR = APP_DIR / "models"

PROGRESS_RE = re.compile(r"\|\s*=*>\s*\|\s*(\d+)\s*/\s*(\d+)")


def models_dir() -> Path:
    d = MODELS_DIR
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return d


def find_sd_cli() -> Path | None:
    exe_dir = Path(sys.executable).resolve().parent
    meipass = Path(getattr(sys, "_MEIPASS", exe_dir))
    for c in (
        meipass / "bin_sd" / "sd" / "sd-cli.exe",
        exe_dir / "bin_sd" / "sd" / "sd-cli.exe",
        Path(__file__).resolve().parent / "bin_sd" / "sd" / "sd-cli.exe",
    ):
        if c.exists():
            return c
    return None


def discover_models() -> list[Path]:
    d = models_dir()
    if not d.exists():
        return []
    return sorted(
        [p for p in d.iterdir() if p.suffix.lower() in (".gguf", ".safetensors")],
        key=lambda p: p.stat().st_size,
    )


def recommend_text() -> str:
    return (
        "Recommended free models (download once, place in the models folder):\n"
        "• Tiny-SD Q4 — 739 MB, fastest on weak CPUs:\n"
        "  https://huggingface.co/turingevo/tiny-sd-gguf/resolve/main/segmind_tiny-sd-q4_K.gguf\n"
        "• SD-Turbo Q4 — 1.85 GB, much better quality:\n"
        "  https://huggingface.co/samoudi/sd-turbo-gguf/resolve/main/sd_turbo_q4_0.gguf"
    )


class ImageGenWorker(QThread):
    """Runs sd-cli.exe without blocking the UI; reports progress as it parses output."""

    progress = Signal(int, str)   # percent, message
    done = Signal(str, float)     # output path, seconds
    failed = Signal(str)

    def __init__(self, cli: Path, model: Path, prompt: str, negative: str,
                 width: int, height: int, steps: int, cfg: float, seed: int,
                 out_path: Path):
        super().__init__()
        self.cli = cli
        self.model = model
        self.prompt = prompt
        self.negative = negative
        self.width = width
        self.height = height
        self.steps = steps
        self.cfg = cfg
        self.seed = seed
        self.out_path = out_path
        self._proc: subprocess.Popen | None = None
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True
        p = self._proc
        if p is not None:
            try:
                p.kill()
            except Exception:
                pass

    def run(self) -> None:  # noqa: D401
        started = time.time()
        threads = max(1, min(4, os.cpu_count() or 2))
        args = [
            str(self.cli),
            "-m", str(self.model),
            "-p", self.prompt,
            "-n", self.negative,
            "-W", str(self.width),
            "-H", str(self.height),
            "--steps", str(self.steps),
            "--cfg-scale", f"{self.cfg:g}",
            "-t", str(threads),
            "-s", str(self.seed),
            "-o", str(self.out_path),
        ]
        tail: list[str] = []
        try:
            self._proc = subprocess.Popen(
                args,
                cwd=str(self.cli.parent),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            assert self._proc.stdout is not None
            for line in self._proc.stdout:
                if self._cancelled:
                    break
                clean = line.strip()
                if clean:
                    tail.append(clean[-200:])
                    tail = tail[-8:]
                m = PROGRESS_RE.search(clean)
                if m:
                    cur, total = int(m.group(1)), int(m.group(2))
                    pct = max(1, min(95, int(cur * 90 / max(1, total)) + 5))
                    self.progress.emit(pct, f"Generating… step {cur}/{total}")
                elif clean.startswith("[I] vae"):
                    self.progress.emit(96, "Decoding image…")
            code = self._proc.wait()
            if self._cancelled:
                self.failed.emit("Generation cancelled.")
                return
            if code != 0 or not self.out_path.exists():
                self.failed.emit("The image engine failed.\n" + "\n".join(tail[-4:]))
                return
            self.progress.emit(100, "Done")
            self.done.emit(str(self.out_path), time.time() - started)
        except FileNotFoundError:
            self.failed.emit("sd-cli.exe was not found in the app bundle.")
        except Exception as exc:  # pragma: no cover
            self.failed.emit(f"Image generation error: {exc}")
