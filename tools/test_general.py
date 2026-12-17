"""General-assistant test: normalisation, retrieval tiers, and online fallback."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "desktop"))
from engine import Engine  # noqa: E402

DB = Path(__file__).resolve().parent.parent / "app/src/main/assets/kuzmix_knowledge.sqlite"
e = Engine(DB)
e.online_enabled = True

questions = [
    "what is photosynthesis",
    "organisms",                 # stemming
    "maths",                     # shorthand
    "colour mixing",             # British spelling
    "why is the sky blue",
    "what is quantum computing",  # likely online
    "who is elon musk",           # online
    "what is the capital of australia",  # online
    "explain blockchain",         # online if absent offline
    "who won the 2022 world cup", # online
    "how to make pancakes",       # online
    "what is the latest news in nigeria",  # online
    "law of demand",
    "difference between mass and weight",
    "how many continents are there",
    "how does the internet work",
    "what is cloud computing",
    "what causes earthquakes",
    "how do vaccines work",
    "who won the 2022 world cup",
    "what is the rule of law",
    "how to cook rice",
]

for q in questions:
    title, body = e.answer(q)
    src = "Wikipedia" if "Source: Wikipedia" in body else "offline"
    head = (title + ": " if title else "") + body.replace("\n", " ")
    print(f"[{src:9s}] {q:38s} -> {head[:110]}")
