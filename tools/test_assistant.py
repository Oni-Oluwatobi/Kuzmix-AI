"""Tests for the new assistant abilities (weather, translate, summarise, dict, local LLM)."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "desktop"))

from engine import Engine  # noqa: E402

DB = Path(__file__).resolve().parent.parent / "app/src/main/assets/kuzmix_knowledge.sqlite"
e = Engine(DB)

LONG = ("Photosynthesis is the process by which green plants use sunlight to make food. "
        "It happens in the chloroplasts, which contain chlorophyll. "
        "Plants take in carbon dioxide from the air and water from the soil. "
        "Using light energy they produce glucose and release oxygen. "
        "The oxygen released supports most life on Earth. "
        "Without photosynthesis food chains would collapse and the atmosphere would change.")

for q in [
    "weather in Lagos",
    "what is the weather in London today",
    "translate to French: Good morning, how are you?",
    "translate Good morning to Spanish",
    "what does serendipity mean",
    "define photosynthesis",
    "Summarize: " + LONG,
    "what time is it",
]:
    title, body = e.answer(q)
    print(f"\nQ: {q[:70]}\n  {title}: {body.replace(chr(10), ' ')[:160]}")

print("\n--- local LLM ---")
from local_llm import LocalLLM  # noqa: E402
llm = LocalLLM()
print("available:", llm.available, "| note:", llm.note)

print("\n--- UI loads with LLM hook ---")
from PySide6.QtWidgets import QApplication  # noqa: E402
import kuzmix_desktop as k  # noqa: E402
app = QApplication([])
win = k.Window(k.Engine(k.find_db()))
print("model label:", win.local_model_label())
win.go("profile")
win.close()
print("OK")
