"""Test the desktop image generator dialog + a tiny real generation."""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "desktop"))

from PySide6.QtWidgets import QApplication  # noqa: E402
import kuzmix_desktop as k  # noqa: E402
from imagegen import ImageGenWorker, find_sd_cli, discover_models, models_dir  # noqa: E402

app = QApplication([])
win = k.Window(k.Engine(k.find_db()))
dlg = k.ImageGenDialog(win)
print("engine:", dlg.engine_label.text())
print("model :", dlg.model_label.text())
print("models dir:", models_dir())
print("found models:", [p.name for p in discover_models()])
assert find_sd_cli() is not None

# Real tiny run (128x128, 1 step, low cfg) to verify the worker wiring.
out = Path(models_dir()).parent / "generated" / "test-tiny.png"
out.parent.mkdir(parents=True, exist_ok=True)
if out.exists():
    out.unlink()
worker = ImageGenWorker(find_sd_cli(), dlg.model, "a red apple", "", 128, 128, 1, 1.5, 42, out)
res = {}
worker.progress.connect(lambda p, m: res.setdefault("progress", []).append((p, m)))
worker.done.connect(lambda p, s: res.setdefault("done", (p, s)))
worker.failed.connect(lambda m: res.setdefault("failed", m))
worker.start()
deadline = time.time() + 600
while worker.isRunning() and time.time() < deadline:
    app.processEvents()
    time.sleep(0.2)
worker.wait(2000)
print("result:", {kk: (vv if kk != "progress" else vv[-2:]) for kk, vv in res.items()})
print("output exists:", out.exists(), out.stat().st_size if out.exists() else 0)
dlg.close()
win.close()
print("IMAGEGEN TEST DONE")
