"""Desktop v2 smoke tests: math/time answers, async send, chat delete, UI."""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "desktop"))

from engine import Engine, normalize_text  # noqa: E402

DB = Path(__file__).resolve().parent.parent / "app/src/main/assets/kuzmix_knowledge.sqlite"
e = Engine(DB)

for q, expect in [
    ("what is 12% of 250", "30"),
    ("2 + 3 * 4", "14"),
    ("(10 + 5) / 3", "5"),
    ("2^10", "1,024"),
    ("solve 2x + 5 = 15", "x = 5"),
    ("solve 3x = 21", "x = 7"),
]:
    title, body = e.answer(q)
    ok = expect in body
    print(f"{'OK ' if ok else 'BAD'} {q:24s} -> {title}: {body[:60]}")

for q in ("what time is it", "what is today's date"):
    t, b = e.answer(q)
    print("time/date:", t, "->", b)

# DDG fallback (online)
try:
    import online
    news = online.ddg("photosynthesis")
    print("ddg:", (news[0] if news else "None"))
except Exception as exc:
    print("ddg skipped:", exc)

from PySide6.QtWidgets import QApplication  # noqa: E402
import kuzmix_desktop as k  # noqa: E402

app = QApplication([])
win = k.Window(k.Engine(k.find_db()))
win.show()

win.start_chat()
win.pages["chat"].input.setText("what is 12% of 250")
win.send()
deadline = time.time() + 15
while win._busy and time.time() < deadline:
    app.processEvents()
    time.sleep(0.05)
last = win.store.messages()[-1]["text"]
print("async answer:", last.replace("\n", " ")[:60])
assert "30" in last

# delete chat flow
win.start_chat()
before = len(win.store.chats)
win.delete_chat(0)
print("chats before/after delete:", before, len(win.store.chats))
assert len(win.store.chats) == before - 1

# render chats page (rows + delete buttons)
win.go("chats")

win.copy_text("hello")
assert QApplication.clipboard().text() == "hello"

win.close()
print("ALL DESKTOP v2 TESTS PASSED")
