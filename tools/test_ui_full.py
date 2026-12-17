"""UI + engine integration test for the desktop app (offscreen)."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "desktop"))

from PySide6.QtWidgets import QApplication  # noqa: E402
import kuzmix_desktop as k  # noqa: E402

app = QApplication([])
win = k.Window(k.Engine(k.find_db()))
win.show()

for page in ("home", "chats", "tools", "profile", "library"):
    win.go(page)
    print("page OK:", page)

lib = win.pages["library"]
domains = win.engine.domains()
print("domains:", len(domains))
lib._open_domain(domains[0][0], domains[0][1])
cats = win.engine.categories(domains[0][0])
lib._open_category(cats[0][0], cats[0][1])
concepts = win.engine.concepts_in(cats[0][0])
print("first concept:", concepts[0])
lib._back()
lib._back()
win.go("tools")

cid, name = concepts[0]
win.open_concept(cid, name)
msgs = win.store.messages()
print("concept chat:", name, "| chars:", len(msgs[-1]["text"]))

win.start_chat()
win.pages["chat"].input.setText("John 3:16")
win.send()
print("bible:", win.store.messages()[-1]["text"][:80])

win.pages["chat"].input.setText("past questions on chemistry")
win.send()
print("exam:", win.store.messages()[-1]["text"][:80])

win.pages["chat"].input.setText("difference between speed and velocity")
win.send()
print("compare:", win.store.messages()[-1]["text"][:80])

win.close()
print("ALL UI TESTS PASSED")
