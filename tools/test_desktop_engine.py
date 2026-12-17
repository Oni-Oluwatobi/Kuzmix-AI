"""Smoke-test the desktop knowledge engine's answers (no GUI)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "desktop"))
import kuzmix_desktop as k  # noqa: E402

engine = k.Engine(k.find_db())
questions = [
    "hi",
    "good morning",
    "who are you",
    "what can you do",
    "thanks",
    "what is photosynthesis",
    "law of demand",
    "how to prepare for waec",
    "what is inflation",
    "first aid for burns",
    "tell me about nigeria history",
    "nigerian history",
    "history of nigeria",
    "what is democracy",
    "how do i study effectively",
    "phone battery draining",
    "zzzz qqqq",
]

for q in questions:
    title, answer = engine.answer(q)
    head = (title + ": " if title else "") + answer.replace("\n", " ")
    print(f"{q:34s} -> {head[:96]}")
