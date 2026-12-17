"""Full-coverage test for the desktop engine (every DB capability)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "desktop"))
from engine import Engine  # noqa: E402

DB = Path(__file__).resolve().parent.parent / "app/src/main/assets/kuzmix_knowledge.sqlite"
e = Engine(DB)

print("stats:", e.stats())
print("domains:", len(e.domains()), "| first:", e.domains()[0])
did = e.domains()[0][0]
cats = e.categories(did)
print("categories:", len(cats), "| first:", cats[0])
print("concepts in first category:", len(e.concepts_in(cats[0][0])))

cases = [
    "John 3:16",
    "Psalm 23",
    "Genesis 1:1",
    "what is photosynthesis",
    "lesson notes on osmosis",
    "past questions on photosynthesis",
    "misconception about photosynthesis",
    "steps for CPR",
    "difference between speed and velocity",
    "compare mitosis and meiosis",
    "how to prepare for waec",
    "who are you",
]

for q in cases:
    title, body = e.answer(q)
    head = (title + ": " if title else "") + body.replace("\n", " ")
    print(f"\n{q}\n  -> {head[:170]}")
