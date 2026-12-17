"""Full-coverage offline engine for the Kuzmix AI desktop app.

Mirrors the Android engine's retrieval strategy:

  1. text normalisation (contractions, Nigerian slang, spelling, stemming)
  2. four-tier FTS: phrase -> OR -> inflection variants -> prefix
  3. ranking by name/alias match, BM25 order and concept quality
  4. typo tolerance (bounded edit distance over names and aliases)
  5. conversation context ("it", "that", "more", "why")
  6. intent routing: definition / why / lesson / exam / misconception /
     procedure / comparison / Bible / disambiguation / library browsing

Uses every content table in kuzmix_knowledge.sqlite.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime

try:
    import online
except Exception:
    online = None
from pathlib import Path

# ==========================================================================
# Text normalisation (port of QueryNormalizer.kt)
# ==========================================================================

CONTRACTIONS = {
    "what's": "what is", "whats": "what is", "wats": "what is", "wat": "what",
    "who's": "who is", "whos": "who is", "where's": "where is", "wheres": "where is",
    "how's": "how is", "hows": "how is", "why's": "why is",
    "i'm": "i am", "you're": "you are", "youre": "you are", "we're": "we are",
    "they're": "they are", "it's": "it is", "that's": "that is", "there's": "there is",
    "don't": "do not", "doesn't": "does not", "didn't": "did not", "isn't": "is not",
    "aren't": "are not", "wasn't": "was not", "can't": "cannot", "cant": "cannot",
    "won't": "will not", "let's": "let us", "lets": "let us",
}

SLANG = {
    "u": "you", "ur": "your", "urs": "yours", "pls": "please", "plz": "please",
    "thx": "thanks", "ty": "thanks", "wetin": "what", "watin": "what",
    "sabi": "know", "fit": "can", "abeg": "please", "una": "you all",
    "gonna": "going to", "wanna": "want to", "gotta": "got to",
}

CANON = {
    "maths": "mathematics", "math": "mathematics", "bio": "biology",
    "chem": "chemistry", "phys": "physics", "econs": "economics",
    "econ": "economics", "govt": "government", "geog": "geography",
    "agric": "agriculture",
    "colour": "color", "colours": "colors", "coloured": "colored",
    "behaviour": "behavior", "behaviours": "behaviors", "behavioural": "behavioral",
    "litre": "liter", "litres": "liters", "metre": "meter", "metres": "meters",
    "centimetre": "centimeter", "kilometre": "kilometer", "millimetre": "millimeter",
    "organise": "organize", "organised": "organized", "organisation": "organization",
    "realise": "realize", "recognise": "recognize", "summarise": "summarize",
    "memorise": "memorize", "apologise": "apologize", "specialise": "specialize",
    "emphasise": "emphasize", "analyse": "analyze", "analysed": "analyzed",
    "centre": "center", "centres": "centers", "defence": "defense",
    "offence": "offense", "practise": "practice", "programme": "program",
    "programmes": "programs", "sulphur": "sulfur", "aluminium": "aluminum",
    "mould": "mold", "fibre": "fiber", "vapour": "vapor", "labour": "labor",
    "favour": "favor", "favourite": "favorite", "neighbour": "neighbor",
    "honour": "honor", "humour": "humor", "rumour": "rumor",
    "catalogue": "catalog", "grey": "gray", "tyre": "tire",
}

STOP = {
    "a", "an", "the", "of", "in", "on", "to", "for", "and", "or", "is", "are",
    "was", "were", "be", "been", "it", "its", "this", "that", "these", "those",
    "do", "does", "did", "can", "could", "will", "would", "should", "may",
    "might", "must", "you", "your", "i", "me", "my", "we", "our", "they",
    "them", "what", "which", "who", "how", "when", "where", "why", "please",
    "tell", "give", "show", "about", "with", "as", "at", "by", "from", "not",
    "no", "yes", "kuzmix", "ai", "explain", "define", "mean", "meaning",
    "define", "describe", "state", "mention", "list", "discuss",
    "there", "many", "much", "more", "most", "some", "any", "all", "every",
    "also", "just", "really", "actually", "please", "thanks", "does", "did",
    "these", "those", "one", "two", "three", "do", "you", "we", "us",
}

RE_LEADING_Q = re.compile(
    r"^(what('s| is| are| was| were)?|who('s| is| was| were)?|where('s| is| are)?|"
    r"when('s| is| are)?|why('s| is| are)?|how('s| does| do| did| is| are)?|"
    r"which('s| is| are)?|define|explain|describe|tell me about|what do you mean by|"
    r"difference between|compare|list|give me|show me|name)\s+",
    re.I,
)


def normalize_text(text: str) -> str:
    t = text.lower().strip().replace("’", "'").replace("‘", "'")
    for src, dst in CONTRACTIONS.items():
        t = re.sub(rf"(?<![a-z0-9']){re.escape(src)}(?![a-z0-9'])", dst, t)
    for src, dst in SLANG.items():
        t = re.sub(rf"(?<![a-z0-9']){re.escape(src)}(?![a-z0-9'])", dst, t)
    t = t.replace("×", "*").replace("÷", "/").replace("−", "-").replace("–", "-")
    t = re.sub(r"[^\w\s*+/^().%-]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t.strip(" ?.,!")


def raw_tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", normalize_text(text)) if t]


def stem(word: str) -> str:
    if len(word) < 4 or not word.isalpha():
        return word
    w = word
    if w.endswith("ied") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith("ies") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith("sses"):
        w = w[:-2]
    elif w.endswith(("ches", "shes", "xes", "zes")):
        w = w[:-2]
    elif w.endswith("ses") and len(w) > 4:
        w = w[:-2]
    elif w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]

    verb = False
    if w.endswith("ing") and len(w) > 5:
        verb, w = True, w[:-3]
    elif w.endswith("ed") and len(w) > 4:
        verb, w = True, w[:-2]
    if verb and len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiou":
        w = w[:-1]
    if len(w) > 4 and w.endswith("e"):
        w = w[:-1]
    return w if len(w) >= 3 else word


def norm_token(word: str) -> str:
    return stem(CANON.get(word, word))


def content_tokens(text: str) -> list[str]:
    return [norm_token(t) for t in raw_tokens(text) if t not in STOP and not t.isdigit()]


def inflections(token: str) -> list[str]:
    """Singular/plural variants for the recall fill tier (Android parity)."""
    t = token
    if len(t) < 3 or t.endswith(("is", "us", "ss")):
        return []
    if t.endswith("ies") and len(t) > 4:
        return [t[:-3] + "y"]
    if t.endswith("es") and len(t) > 4 and re.search(r"[sxz]es$|[csz]hes$", t):
        return [t[:-2]]
    if t.endswith("s"):
        return [t[:-1]]
    if t.endswith("y") and len(t) > 3 and t[-2] not in "aeiou":
        return [t[:-1] + "ies"]
    if re.search(r"[sxz]$|[csz]h$", t):
        return [t + "es", t + "s"]
    return [t + "s"]


def edit_distance(a: str, b: str, limit: int) -> int:
    if a == b:
        return 0
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    if not a or not b:
        return max(len(a), len(b))
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        row_min = i
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            row_min = min(row_min, cur[j])
        if row_min > limit:
            return limit + 1
        prev = cur
    return prev[-1]


def tidy(text: str) -> str:
    def fix(m: re.Match) -> str:
        chunk = m.group(0)
        letters = [c for c in chunk if c.isalpha()]
        if letters and sum(c.isupper() for c in letters) / len(letters) > 0.75 and len(chunk) > 24:
            return chunk.capitalize()
        return chunk
    text = re.sub(r"[A-Z][A-Z0-9 ,'\-&/]{20,}", fix, text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def clip(text: str, limit: int) -> str:
    text = tidy(text)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for sep in (". ", "\n"):
        idx = cut.rfind(sep)
        if idx > limit * 0.55:
            return cut[: idx + 1].rstrip() + "…"
    return cut.rsplit(" ", 1)[0] + "…"


def _json_list(raw) -> list:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


# ==========================================================================
# Intent patterns
# ==========================================================================

RE_GREET = re.compile(r"^(hi+|hey+|hello+|yo|sup|how far|good (morning|afternoon|evening|day)|greetings)\b", re.I)
RE_THANKS = re.compile(r"\b(thanks|thank you|thx|appreciate)\b", re.I)
RE_BYE = re.compile(r"\b(bye|goodbye|see you|later)\b", re.I)
RE_IDENTITY = re.compile(r"\b(who are you|what are you|your name|what is kuzmix|about you)\b", re.I)
RE_HELP = re.compile(r"\b(what can you do|help me|how do you work|capabilities|what can i ask)\b", re.I)
RE_COMPARE = re.compile(r"\b(difference between|compare|versus|vs\.?)\b", re.I)
RE_LESSON = re.compile(r"\b(lesson|notes?|read|full (topic|explanation)|in detail|study (notes|material))\b", re.I)
RE_EXAM = re.compile(r"\b(past questions?|exam questions?|practice questions?|quiz me|test me)\b", re.I)
RE_MISCONCEPTION = re.compile(r"\b(misconception|myth|is it true that|common mistake|people think)\b", re.I)
RE_PROCEDURE = re.compile(r"\b(procedure|steps?|how (do|to) (i|you|we)? ?(perform|do|carry out|apply)|walk me through)\b", re.I)
RE_WHY = re.compile(r"\b(why|reason|cause|because)\b", re.I)
RE_FOLLOWUP = re.compile(
    r"^(it|that|this|them|those|more|and|why|how so|explain more|continue|"
    r"example|an example|simpler|simpler please|again|formula|eli5|in short)\b", re.I)
RE_SUMMARIZE = re.compile(r"^\s*(summari[sz]e|tl;?dr|summary)\b[:\s-]*", re.I)
RE_TRANSLATE = re.compile(
    r"^\s*translate\s+(?:this|it|the following)?\s*(?:to|into|in)\s+"
    r"([A-Za-z]+)\s*[:\-]?\s*(.*)$", re.I | re.S)
RE_TRANSLATE_ALT = re.compile(
    r"^\s*translate\s*[:\-]?\s*(.+?)\s+(?:to|into)\s+([A-Za-z]+)\s*$", re.I | re.S)
RE_CONVERT = re.compile(
    r"^(?:convert\s+)?([+-]?\d+(?:\.\d+)?)\s*([a-zA-Z°]+)\s+(?:to|in|into)\s+([a-zA-Z°]+)\s*$",
    re.I)
RE_DEFINE = re.compile(r"^(?:what does|what is the meaning of|meaning of|define)\s+(?:the word\s+)?([a-z][a-z\-']+)\s*\??$", re.I)
RE_WEATHER = re.compile(
    r"\b(?:weather|temperature|forecast|raining|rain|hot|cold)\b.*?\b(?:in|at|for|of)\s+([A-Za-z][A-Za-z .'\-]{1,30})",
    re.I)
WEATHER_FILLER = re.compile(r"\b(today|now|tomorrow|tonight|please|this week|currently|right now)\b.*$", re.I)

# unit -> (family, factor to family base)
UNITS = {
    "km": ("length", 1000), "kilometer": ("length", 1000), "kilometre": ("length", 1000),
    "kilometers": ("length", 1000), "kilometres": ("length", 1000),
    "m": ("length", 1), "meter": ("length", 1), "metre": ("length", 1),
    "meters": ("length", 1), "metres": ("length", 1),
    "cm": ("length", 0.01), "centimeter": ("length", 0.01), "centimetre": ("length", 0.01),
    "mm": ("length", 0.001),
    "mi": ("length", 1609.344), "mile": ("length", 1609.344), "miles": ("length", 1609.344),
    "ft": ("length", 0.3048), "foot": ("length", 0.3048), "feet": ("length", 0.3048),
    "in": ("length", 0.0254), "inch": ("length", 0.0254), "inches": ("length", 0.0254),
    "yd": ("length", 0.9144), "yard": ("length", 0.9144), "yards": ("length", 0.9144),
    "kg": ("mass", 1000), "kilogram": ("mass", 1000), "kilograms": ("mass", 1000),
    "g": ("mass", 1), "gram": ("mass", 1), "grams": ("mass", 1),
    "mg": ("mass", 0.001), "lb": ("mass", 453.592), "lbs": ("mass", 453.592),
    "pound": ("mass", 453.592), "pounds": ("mass", 453.592),
    "oz": ("mass", 28.3495), "ounce": ("mass", 28.3495), "ounces": ("mass", 28.3495),
    "l": ("volume", 1), "liter": ("volume", 1), "litre": ("volume", 1),
    "liters": ("volume", 1), "litres": ("volume", 1),
    "ml": ("volume", 0.001), "gal": ("volume", 3.78541), "gallon": ("volume", 3.78541),
    "gallons": ("volume", 3.78541),
    "c": ("temp", 0), "°c": ("temp", 0), "celsius": ("temp", 0),
    "f": ("temp", 0), "°f": ("temp", 0), "fahrenheit": ("temp", 0),
    "k": ("temp", 0), "kelvin": ("temp", 0),
    "kmh": ("speed", 1 / 3.6), "kph": ("speed", 1 / 3.6),
    "mph": ("speed", 0.44704), "ms": ("speed", 1),
    "min": ("time", 60), "minute": ("time", 60), "minutes": ("time", 60),
    "h": ("time", 3600), "hr": ("time", 3600), "hour": ("time", 3600),
    "hours": ("time", 3600), "s": ("time", 1), "sec": ("time", 1),
    "second": ("time", 1), "seconds": ("time", 1),
    "day": ("time", 86400), "days": ("time", 86400),
}
RE_BIBLE = re.compile(
    r"^(?P<book>(?:[1-3]\s*)?[A-Za-z][A-Za-z.\s]{1,24}?)\s*"
    r"(?P<ch>\d{1,3})(?:\s*[:.]\s*(?P<v1>\d{1,3})(?:\s*-\s*(?P<v2>\d{1,3}))?)?$"
)

INTENT_WORDS = re.compile(
    r"\b(lesson notes?|lesson|notes?|past questions?|exam questions?|practice questions?|"
    r"misconceptions?|myths?|steps?|procedures?|process|difference between|compare|"
    r"versus|vs\.?|what is|what are|who is|tell me about|explain|define|describe|"
    r"give me|show me|list)\b",
    re.I,
)

RE_MATH_CMD = re.compile(r"^(what is|what's|whats|calculate|compute|evaluate|solve|find|work out)\s+", re.I)
RE_EQUATION = re.compile(
    r"^(?:solve(?:\s+for\s+x)?\s*[:\-]?\s*)?"
    r"([+-]?\d*\.?\d*)\s*x\s*(?:([+-]\s*\d+\.?\d*))?\s*=\s*([+-]?\d+\.?\d*)$", re.I)
RE_PERCENT_OF = re.compile(r"^(\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(\d+(?:\.\d+)?)$", re.I)
RE_TIME = re.compile(r"\b(what time is it|what's the time|whats the time|current time|time now|what time)\b", re.I)
RE_DATE = re.compile(r"\b(today's date|todays date|what is the date|what's the date|what day is (it|today)|today's day|current date)\b", re.I)

BOOK_ALIASES = {
    "gen": "Genesis", "ex": "Exodus", "exod": "Exodus", "lev": "Leviticus",
    "num": "Numbers", "deut": "Deuteronomy", "josh": "Joshua", "judg": "Judges",
    "ruth": "Ruth", "1sam": "1 Samuel", "2sam": "2 Samuel", "1kgs": "1 Kings",
    "2kgs": "2 Kings", "1chr": "1 Chronicles", "2chr": "2 Chronicles",
    "ezra": "Ezra", "neh": "Nehemiah", "esth": "Esther", "job": "Job",
    "ps": "Psalms", "psalm": "Psalms", "psa": "Psalms", "prov": "Proverbs",
    "eccl": "Ecclesiastes", "song": "Song of Solomon", "isa": "Isaiah",
    "jer": "Jeremiah", "lam": "Lamentations", "ezek": "Ezekiel", "dan": "Daniel",
    "hos": "Hosea", "joel": "Joel", "amos": "Amos", "obad": "Obadiah",
    "jonah": "Jonah", "mic": "Micah", "nah": "Nahum", "hab": "Habakkuk",
    "zeph": "Zephaniah", "hag": "Haggai", "zech": "Zechariah", "mal": "Malachi",
    "matt": "Matthew", "mt": "Matthew", "mark": "Mark", "mk": "Mark",
    "luke": "Luke", "lk": "Luke", "john": "John", "jn": "John", "joh": "John",
    "acts": "Acts", "rom": "Romans", "1cor": "1 Corinthians", "2cor": "2 Corinthians",
    "gal": "Galatians", "eph": "Ephesians", "phil": "Philippians",
    "col": "Colossians", "1thess": "1 Thessalonians", "2thess": "2 Thessalonians",
    "1tim": "1 Timothy", "2tim": "2 Timothy", "titus": "Titus", "phlm": "Philemon",
    "heb": "Hebrews", "jas": "James", "1pet": "1 Peter", "2pet": "2 Peter",
    "1jn": "1 John", "2jn": "2 John", "3jn": "3 John", "jude": "Jude",
    "rev": "Revelation",
}


class Engine:
    LOW_QUALITY = re.compile(
        r"\b(JSS\s?[123]|SS\s?[123]|lesson notes|term|scheme|corpus|curriculum)\b", re.I)

    def __init__(self, db: Path):
        self.conn = sqlite3.connect(str(db), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.books = [r["book"] for r in self.conn.execute(
            "SELECT DISTINCT book FROM bible_verses ORDER BY book_order")]
        self._stats = {
            "concepts": self._count("concepts"),
            "records": self._count("knowledge_records"),
            "chunks": self._count("chunks"),
            "verses": self._count("bible_verses"),
            "aliases": self._count("aliases"),
        }
        self.count = self._stats["concepts"]
        self.ctx_id: str | None = None
        self.ctx_name: str | None = None
        self.online_enabled = True
        self.llm = None

    def _count(self, table: str) -> int:
        return self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def stats(self) -> dict[str, int]:
        return dict(self._stats)

    # ------------------------------------------------------------------ FTS
    def _fts(self, match: str, limit: int) -> list[str]:
        try:
            rows = self.conn.execute(
                """SELECT concept_id FROM knowledge_fts
                   WHERE knowledge_fts MATCH ? ORDER BY rank LIMIT ?""",
                (match, limit)).fetchall()
        except sqlite3.OperationalError:
            return []
        out, seen = [], set()
        for r in rows:
            cid = r["concept_id"]
            if cid and cid not in seen:
                seen.add(cid)
                out.append(cid)
        return out

    @staticmethod
    def _quote(terms) -> str:
        cleaned = [t.replace('"', " ").strip() for t in terms if t and t.strip()]
        return " OR ".join(f'"{t}"' for t in dict.fromkeys(cleaned))

    def candidates(self, query: str, limit: int = 40) -> list[str]:
        norm = normalize_text(query)
        raws = [t for t in re.findall(r"[a-z0-9]+", norm) if t not in STOP and len(t) > 1]
        stems = [norm_token(t) for t in raws]

        found: list[str] = []
        seen: set[str] = set()

        def add(ids):
            for cid in ids:
                if cid not in seen:
                    seen.add(cid)
                    found.append(cid)

        phrase = RE_LEADING_Q.sub("", norm).strip()
        if phrase:
            add(self._fts(f'"{phrase}"', limit))

        for group in (raws, stems):
            if group and len(found) < limit:
                add(self._fts(self._quote(group), limit))

        variants = []
        for t in raws:
            variants.extend(inflections(t))
        if variants and len(found) < limit // 2:
            add(self._fts(self._quote(variants), limit))

        prefixes = [t for t in raws if len(t) >= 3]
        if prefixes and len(found) < limit // 2:
            add(self._fts(" OR ".join(f'"{t}"*' for t in prefixes), limit))

        return found[:limit]

    # ------------------------------------------------------------- concept
    def _concept(self, cid: str):
        return self.conn.execute(
            """SELECT id, name, summary_definition, primary_explanation,
                      key_properties_json, applications_json
               FROM concepts WHERE id=?""", (cid,)).fetchone()

    def _exact(self, text: str):
        key = " ".join(re.findall(r"[a-z0-9]+", normalize_text(text)))
        if not key:
            return None
        row = self.conn.execute(
            "SELECT concept_id FROM aliases WHERE alias_normalized=? LIMIT 1", (key,)).fetchone()
        if row:
            return self._concept(row["concept_id"])
        row = self.conn.execute(
            "SELECT id FROM concepts WHERE canonical_name_normalized=? LIMIT 1", (key,)).fetchone()
        if row:
            return self._concept(row["id"])
        return None

    def _fuzzy(self, query: str):
        """Typo tolerance across concept names and aliases (Android parity)."""
        words = [w for w in re.findall(r"[a-z]+", normalize_text(query)) if len(w) >= 4]
        if not words:
            return None
        best, best_d = None, 99
        for w in words[:3]:
            budget = 1 if len(w) <= 5 else 2
            rows = self.conn.execute(
                """SELECT id, name FROM concepts
                   WHERE name LIKE ? OR canonical_name_normalized LIKE ?
                   LIMIT 120""",
                (f"{w[:3]}%", f"{w[:3]}%")).fetchall()
            for r in rows:
                for cand in [r["name"]] + [
                    a["alias"] for a in self.conn.execute(
                        "SELECT alias FROM aliases WHERE concept_id=? LIMIT 4", (r["id"],))]:
                    cand_n = normalize_text(cand)
                    toks = [c for c in cand_n.split() if c not in STOP]
                    if not toks:
                        continue
                    d = min(edit_distance(w, c, budget) for c in toks)
                    if d <= budget and d < best_d:
                        best, best_d = r["id"], d
        return self._concept(best) if best else None

    def _score(self, cid: str, rank: int, query: str) -> float:
        c = self._concept(cid)
        if not c:
            return -1.0
        return self._score_concept(c, rank, query)[0]

    def _score_concept(self, c, rank: int, query: str) -> tuple[float, float]:
        """(score, name_hit) — name_hit is the share of query terms in the title."""
        q = set(content_tokens(query))
        q = {t for t in q if t}
        name_t = set(content_tokens(c["name"]))
        text_t = set(content_tokens(
            f"{c['name']} {c['summary_definition'] or ''} {c['primary_explanation'] or ''}"))

        name_hit = len(q & name_t) / len(q) if q else 0.0
        coverage = len(q & text_t) / len(q) if q else 0.0
        prior = 1.0 - rank / 60.0

        score = 0.20 * prior + 0.50 * name_hit + 0.30 * coverage
        if normalize_text(c["name"]) and normalize_text(c["name"]) in normalize_text(query):
            score += 0.8
        if self.LOW_QUALITY.search(c["name"]):
            score -= 0.5
        blob = (c["summary_definition"] or "").lower()
        if "lesson notes" in blob or "scheme of work" in blob:
            score -= 0.8

        # Multi-word questions missing key words are weak matches, not answers.
        if len(q) >= 2 and coverage < 0.60:
            score *= 0.35
        recs = self.conn.execute(
            """SELECT COUNT(*) FROM knowledge_records
               WHERE concept_id=? AND record_type IN
                 ('definition','detailed_explanation','principle','law','theorem')""",
            (c["id"],)).fetchone()[0]
        score += min(recs, 3) * 0.06
        return score, name_hit

    def best_scored(self, query: str) -> tuple[object | None, float, float]:
        ids = self.candidates(query)
        if ids:
            ranked = []
            for i, cid in enumerate(ids):
                c = self._concept(cid)
                if not c:
                    continue
                s, hit = self._score_concept(c, i, query)
                ranked.append((s, hit, c))
            if ranked:
                ranked.sort(key=lambda x: x[0], reverse=True)
                if ranked[0][0] > 0.15:
                    return ranked[0][2], ranked[0][0], ranked[0][1]
        fuzzy = self._fuzzy(query)
        return fuzzy, (0.4 if fuzzy else 0.0), (1.0 if fuzzy else 0.0)

    def best(self, query: str):
        return self.best_scored(query)[0]

    def set_llm(self, llm) -> None:
        self.llm = llm

    def _llm_context(self, query: str, concept) -> str:
        parts: list[str] = []
        if concept is not None:
            parts.append(f"{concept['name']}: {concept['summary_definition'] or ''}")
            if concept["primary_explanation"]:
                parts.append(clip(concept["primary_explanation"], 700))
        for cid in self.candidates(query, 5):
            c = self._concept(cid)
            if c is None or (concept is not None and c["id"] == concept["id"]):
                continue
            if self.LOW_QUALITY.search(c["name"]):
                continue
            parts.append(f"{c['name']}: {clip(c['summary_definition'] or '', 280)}")
            if len(parts) >= 5:
                break
        return "\n\n".join(parts) or "No matching notes in the local knowledge core."

    def _online(self, query: str):
        if not self.online_enabled or online is None:
            return None
        try:
            return online.answer(query)
        except Exception:
            return None

    # ------------------------------------------------------------- context
    def _remember(self, c):
        if c:
            self.ctx_id = c["id"]
            self.ctx_name = c["name"]

    def _from_context(self):
        if self.ctx_id:
            return self._concept(self.ctx_id)
        return None

    # ------------------------------------------------------------ maths/time
    @staticmethod
    def _safe_eval(expr: str) -> float | None:
        """Evaluate arithmetic with a tiny AST whitelist — no eval()."""
        import ast as _ast
        import operator as _op

        expr = expr.replace("^", "**")
        ops = {_ast.Add: _op.add, _ast.Sub: _op.sub, _ast.Mult: _op.mul,
               _ast.Div: _op.truediv, _ast.Pow: _op.pow, _ast.Mod: _op.mod,
               _ast.USub: _op.neg, _ast.UAdd: _op.pos}

        def ev(node):
            if isinstance(node, _ast.Expression):
                return ev(node.body)
            if isinstance(node, _ast.Constant) and isinstance(node.value, (int, float)):
                return node.value
            if isinstance(node, _ast.BinOp) and type(node.op) in ops:
                return ops[type(node.op)](ev(node.left), ev(node.right))
            if isinstance(node, _ast.UnaryOp) and type(node.op) in ops:
                return ops[type(node.op)](ev(node.operand))
            raise ValueError("unsupported")

        if len(expr) > 80 or not re.fullmatch(r"[\d\s+\-*/().%^]+", expr):
            return None
        try:
            val = ev(_ast.parse(expr, mode="eval"))
            return float(val)
        except Exception:
            return None

    @staticmethod
    def _fmt_num(v: float) -> str:
        if abs(v - round(v)) < 1e-9:
            return f"{int(round(v)):,}"
        return f"{v:,.4f}".rstrip("0").rstrip(".")

    def _quick_answer(self, q: str) -> tuple[str, str] | None:
        text = q.strip()
        if RE_TIME.search(text):
            return "Current time", datetime.now().strftime("%I:%M %p").lstrip("0")
        if RE_DATE.search(text):
            return "Today's date", datetime.now().strftime("%A, %d %B %Y")

        raw = re.sub(r"\s+", " ", text.lower()).replace("×", "*").replace("÷", "/").strip()
        core = RE_MATH_CMD.sub("", raw).strip(" ?.")
        if not core:
            return None

        m = RE_EQUATION.match(core)
        if m:
            a = float(m.group(1)) if m.group(1) not in ("", "+", "-") else (
                1.0 if m.group(1) != "-" else -1.0)
            b = float(m.group(2).replace(" ", "")) if m.group(2) else 0.0
            c = float(m.group(3))
            if a == 0:
                return "Solve for x", "This equation has no x term, so it cannot be solved for x."
            x = (c - b) / a
            return "Solve for x", f"x = {self._fmt_num(x)}"
        m = RE_PERCENT_OF.match(core)
        if m:
            result = float(m.group(1)) / 100.0 * float(m.group(2))
            return "Percentage", f"{self._fmt_num(float(m.group(1)))}% of {self._fmt_num(float(m.group(2)))} = {self._fmt_num(result)}"
        if re.match(r"^[\d\s+\-*/().%^]+$", core) and re.search(r"[\d)]\s*[+\-*/^%]\s*[\d(]|[\d)]\s*%", core):
            val = self._safe_eval(core.replace("%", "/100"))
            if val is not None:
                return "Calculator", f"{core} = {self._fmt_num(val)}"
        return None

    def _convert(self, q: str) -> tuple[str, str] | None:
        t = re.sub(r"^\s*convert\s+", "", q.strip().lower()).rstrip("?").strip()
        m = RE_CONVERT.match(t)
        if not m:
            return None
        u1 = m.group(2).lower().strip(".")
        u2 = m.group(3).lower().strip(".")
        if u1 not in UNITS or u2 not in UNITS:
            return None
        val = float(m.group(1))
        fam1, base1 = UNITS[u1]
        fam2, base2 = UNITS[u2]
        if fam1 != fam2:
            return ("Converter", f"Cannot convert {u1} to {u2} — different quantities.")
        if fam1 == "temp":
            c = (val - 32) * 5 / 9 if u1 in ("f", "°f", "fahrenheit") else (
                val - 273.15 if u1 in ("k", "kelvin") else val)
            out = c * 9 / 5 + 32 if u2 in ("f", "°f", "fahrenheit") else (
                c + 273.15 if u2 in ("k", "kelvin") else c)
        else:
            out = val * base1 / base2
        return "Converter", f"{self._fmt_num(val)} {u1} = {self._fmt_num(out)} {u2}"

    def _weather(self, q: str) -> tuple[str, str] | None:
        m = RE_WEATHER.search(q)
        if not m:
            return None
        city = WEATHER_FILLER.sub("", m.group(1)).strip(" ?.!,:;")
        if not city:
            return None
        if not self.online_enabled or online is None:
            return ("Weather", "Live weather needs the internet. Turn on Profile → "
                    "Online knowledge and try again.")
        got = online.weather(city)
        if got:
            return got
        return ("Weather", f"I couldn't reach the weather service for {city.title()} right now. "
                "Check your connection or try a major city (Lagos, Abuja, London…).")

    def _translate(self, q: str) -> tuple[str, str] | None:
        text = q.strip()
        m = RE_TRANSLATE.match(text)
        if m:
            lang, body = m.group(1).strip(), m.group(2).strip()
        else:
            m = RE_TRANSLATE_ALT.match(text)
            if not m:
                return None
            body, lang = m.group(1).strip(), m.group(2).strip()
        if lang.lower() not in ("english", "french", "spanish", "german", "portuguese",
                                "italian", "arabic", "chinese", "japanese", "korean",
                                "russian", "hindi", "yoruba", "igbo", "hausa", "swahili",
                                "turkish", "dutch"):
            return None
        if not body:
            return ("Translate", f"What should I translate to {lang.title()}? "
                    "Example: Translate to French: Good morning")
        if not self.online_enabled or online is None:
            return ("Translate", "Translation uses a free online service. Turn on "
                    "Profile → Online knowledge to use it.")
        got = online.translate(body, lang)
        if got:
            return got
        return ("Translate", "I couldn't reach the translation service right now. "
                "Check your connection and try again.")

    @staticmethod
    def _define_word(q: str) -> str | None:
        m = RE_DEFINE.match(q.strip())
        return m.group(1) if m else None

    def _summarize(self, q: str) -> tuple[str, str] | None:
        """Extractive summary: frequency-scored sentences, fully offline."""
        m = RE_SUMMARIZE.match(q)
        if not m:
            return None
        text = q[m.end():].strip()
        if len(text) < 60:
            return ("Summarizer",
                    "Paste the text to summarise after “Summarize:” — for example:\n"
                    "Summarize: <your long text>")
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 20]
        if len(sentences) <= 2:
            return ("Summary", clip(text, 600))
        freq: dict[str, int] = {}
        for w in raw_tokens(text):
            if w not in STOP and len(w) > 2:
                freq[norm_token(w)] = freq.get(norm_token(w), 0) + 1
        scored = []
        for i, sent in enumerate(sentences):
            toks = [norm_token(t) for t in raw_tokens(sent) if t not in STOP]
            if not toks:
                continue
            score = sum(freq.get(t, 0) for t in toks) / (len(toks) ** 0.5)
            if i == 0:
                score *= 1.25
            if i == len(sentences) - 1:
                score *= 1.1
            scored.append((score, i, sent))
        take = min(4, max(1, len(sentences) // 2))
        top = sorted(scored, reverse=True)[:take]
        top.sort(key=lambda x: x[1])
        bullets = "\n".join(f"• {tidy(s)}" for _, _, s in top)
        words_in = len(text.split())
        words_out = sum(len(s.split()) for _, _, s in top)
        return "Summary", f"{bullets}\n\n({words_out} words from {words_in})"

    # -------------------------------------------------------------- intents
    def smalltalk(self, q: str) -> str | None:
        text = q.strip()
        if not text:
            return None
        if RE_IDENTITY.search(text):
            s = self.stats()
            return ("I'm Kuzmix AI — an offline study assistant on your computer. "
                    f"My core holds {s['concepts']:,} concepts, {s['chunks']:,} lesson chunks, "
                    f"{s['verses']:,} Bible verses and exam questions from real papers. "
                    "Nothing you type leaves this device.")
        if RE_HELP.search(text):
            return ("I can explain concepts and laws, read lesson notes, pull past exam "
                    "questions, compare two concepts, correct misconceptions, walk through "
                    "procedures, look up Bible verses, and browse the whole library.\n\n"
                    "Try “why is the sky blue”, “lesson notes on osmosis”, "
                    "“past questions on chemistry”, “difference between speed and velocity” "
                    "or “John 3:16”.")
        if RE_GREET.match(text) and len(text) < 40:
            hour = datetime.now().hour
            part = "morning" if hour < 12 else "afternoon" if hour < 17 else "evening"
            return (f"Good {part}! What would you like to study? Ask for a concept, a lesson, "
                    "past questions, a comparison, a procedure or a Bible verse.")
        if RE_THANKS.search(text) and len(text) < 40:
            return "You're welcome. Ask me anything else whenever you're ready."
        if RE_BYE.search(text) and len(text) < 40:
            return "Goodbye — good luck with your studies."
        return None

    # --------------------------------------------------------------- bible
    def _book(self, raw: str) -> str | None:
        key = re.sub(r"[^a-z0-9 ]", " ", raw.lower())
        key = re.sub(r"\s+", " ", key).strip()
        compact = key.replace(" ", "")
        if not key:
            return None
        for alias, book in BOOK_ALIASES.items():
            if compact == alias or key == book.lower():
                return book
        for book in self.books:
            if key == book.lower() or key == book.lower().replace(" ", ""):
                return book
        for book in self.books:
            if len(key) >= 3 and book.lower().startswith(key):
                return book
        return None

    def bible(self, q: str) -> tuple[str, str] | None:
        m = RE_BIBLE.match(q.strip())
        if not m:
            return None
        book = self._book(m.group("book"))
        if not book:
            return None
        ch = int(m.group("ch"))
        v1, v2 = m.group("v1"), m.group("v2")
        if v1:
            lo = int(v1)
            hi = int(v2) if v2 else lo
            rows = self.conn.execute(
                "SELECT ref, text FROM bible_verses WHERE book=? AND chapter=? "
                "AND verse BETWEEN ? AND ? ORDER BY verse", (book, ch, min(lo, hi), max(lo, hi))).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT ref, text FROM bible_verses WHERE book=? AND chapter=? "
                "ORDER BY verse LIMIT 30", (book, ch)).fetchall()
        if not rows:
            return None
        title = rows[0]["ref"] if len(rows) == 1 else f"{book} {ch}"
        body = "\n".join(f"{r['ref']} — {r['text']}" for r in rows)
        return title, clip(body, 2200) if len(rows) > 4 else body

    # ------------------------------------------------------------- answer
    def answer(self, question: str) -> tuple[str, str]:
        talk = self.smalltalk(question)
        if talk:
            return "", talk

        quick = self._quick_answer(question)
        if quick:
            return quick

        converted = self._convert(question)
        if converted:
            return converted

        weather = self._weather(question)
        if weather:
            return weather

        translated = self._translate(question)
        if translated:
            return translated

        summarized = self._summarize(question)
        if summarized:
            return summarized

        verse = self.bible(question)
        if verse:
            self.ctx_id, self.ctx_name = None, None
            return verse

        if RE_COMPARE.search(question):
            compared = self._compare(question)
            if compared:
                return compared

        core = " ".join(raw_tokens(INTENT_WORDS.sub(" ", question))) or question
        ambiguous = self._ambiguous(question, core)
        if ambiguous:
            return ambiguous

        # Follow-ups ("more", "why", "explain that") reuse the last concept.
        if RE_FOLLOWUP.match(question.strip()) and len(raw_tokens(question)) <= 4:
            current = self._from_context()
        else:
            current = None
        score = 1.0
        hit = 1.0
        if current:
            concept = current
        else:
            concept = self._exact(question) or self._exact(core)
            if concept is None:
                concept, score, hit = self.best_scored(core)

        # A local LLM (Ollama / GGUF) answers first when one is available.
        if getattr(self, "llm", None) is not None and getattr(self.llm, "available", False):
            try:
                generated = self.llm.answer(question, self._llm_context(question, concept))
            except Exception:
                generated = None
            if generated:
                return "", f"{generated}\n\n— answered by local model ({self.llm.note})"

        # Weak, off-title or missing offline result: consult Wikipedia when enabled.
        qn = len(set(content_tokens(question)))
        weak = concept is None or score < 0.35 or hit < 0.75
        if weak:
            if concept is None and self.online_enabled and online is not None:
                word = self._define_word(question)
                if word:
                    dic = online.dictionary(word)
                    if dic:
                        return dic
            web = self._online(question)
            if web:
                return web

        if concept is None:
            return "", self._miss(question)

        self._remember(concept)

        if RE_MISCONCEPTION.search(question):
            got = self._misconceptions(concept)
            if got:
                return got
        if RE_PROCEDURE.search(question):
            got = self._procedure(concept)
            if got:
                return got
        if RE_EXAM.search(question):
            got = self._exam_questions(concept, question)
            if got:
                return got
            return (f"{concept['name']} — exam questions",
                    "I don't have past questions stored for this exact topic. Try a "
                    "subject-level request such as “past questions on chemistry”.")
        if RE_LESSON.search(question):
            got = self._lesson(concept)
            if got:
                return got
        return self._rich(concept, why=bool(RE_WHY.search(question)))

    def _strip_intent(self, q: str) -> str:
        core = INTENT_WORDS.sub(" ", q)
        core = re.sub(r"\b(on|about|for|of|the|a|an|to|with)\b", " ", core, flags=re.I)
        return re.sub(r"\s+", " ", core).strip(" ?.,!")

    def _ambiguous(self, q: str, core: str) -> tuple[str, str] | None:
        for text in (core, q):
            key = " ".join(re.findall(r"[a-z0-9]+", normalize_text(text)))
            if not key or len(key.split()) > 3:
                continue
            rows = self.conn.execute(
                """SELECT d.term, d.distinguishing_context, d.disambiguation_hint, c.name
                   FROM disambiguations d JOIN concepts c ON c.id = d.concept_id
                   WHERE d.term_normalized=? ORDER BY d.sort_priority""", (key,)).fetchall()
            if len(rows) >= 2:
                lines = [f"“{rows[0]['term']}” can mean more than one thing:"]
                for r in rows[:4]:
                    lines.append(f"• {r['name']} — {clip(r['distinguishing_context'], 130)} "
                                 f"({clip(r['disambiguation_hint'], 90)})")
                lines.append("Ask about one of these specifically for the full answer.")
                return f"{rows[0]['term']} — which one?", "\n".join(lines)
        return None

    # ------------------------------------------------------------- outputs
    def _records(self, cid: str, types: tuple[str, ...], limit: int = 3):
        marks = ",".join("?" for _ in types)
        return self.conn.execute(
            f"""SELECT record_type, title, content FROM knowledge_records
                WHERE concept_id=? AND record_type IN ({marks})
                ORDER BY CASE record_type
                    WHEN 'definition' THEN 0 WHEN 'detailed_explanation' THEN 1
                    WHEN 'explanation' THEN 2 ELSE 3 END
                LIMIT ?""", (cid, *types, limit)).fetchall()

    def _rich(self, c, why: bool = False) -> tuple[str, str]:
        parts = [tidy(c["summary_definition"] or "")]

        recs = self._records(c["id"], (
            "detailed_explanation", "explanation", "principle", "law", "theorem",
            "formula", "classification", "example", "historical_event", "process",
        ), 2)
        added = 0
        for r in recs:
            text = tidy(r["content"] or "")
            if not text or text[:60] in "\n".join(parts):
                continue
            if why and added == 0:
                parts.append(clip(text, 900))
            else:
                parts.append(clip(text, 550))
            added += 1
            if added == 2:
                break

        if not added:
            explanation = tidy(c["primary_explanation"] or "")
            if explanation and explanation != parts[0]:
                parts.append(clip(explanation, 750))

        props = [str(p) for p in _json_list(c["key_properties_json"])[:4] if str(p).strip()]
        if props:
            parts.append("Key points:\n" + "\n".join(f"• {clip(p, 150)}" for p in props))

        apps = [str(a) for a in _json_list(c["applications_json"])[:3] if str(a).strip()]
        if apps:
            parts.append("Applications:\n" + "\n".join(f"• {clip(a, 140)}" for a in apps))

        misc = self.conn.execute(
            "SELECT misconception_text, correction_text FROM misconceptions "
            "WHERE concept_id=? LIMIT 1", (c["id"],)).fetchone()
        if misc:
            parts.append("Common misconception: " + tidy(misc["misconception_text"]) +
                         "\nCorrection: " + tidy(misc["correction_text"]))

        related = self._related(c["id"])
        if related:
            parts.append("Related: " + " · ".join(related[:5]))

        return c["name"], clip("\n\n".join(p for p in parts if p), 1900)

    def _lesson(self, c) -> tuple[str, str] | None:
        rows = self.conn.execute(
            """SELECT text_content FROM chunks
               WHERE concept_id=? AND chunk_type='lesson_notes'
               ORDER BY chunk_index LIMIT 3""", (c["id"],)).fetchall()
        if not rows:
            rows = self.conn.execute(
                """SELECT text_content FROM chunks
                   WHERE concept_id=? AND chunk_type!='exam_questions'
                   ORDER BY chunk_index LIMIT 3""", (c["id"],)).fetchall()
        if not rows:
            return None
        return f"{c['name']} — lesson notes", clip(
            "\n\n".join(clip(r["text_content"], 520) for r in rows), 2100)

    def _exam_questions(self, c, query: str) -> tuple[str, str] | None:
        rows = self.conn.execute(
            """SELECT text_content FROM chunks
               WHERE concept_id=? AND chunk_type='exam_questions'
               ORDER BY chunk_index LIMIT 2""", (c["id"],)).fetchall()
        if not rows:
            toks = content_tokens(self._strip_intent(query)) or content_tokens(c["name"])
            if toks:
                try:
                    rows = self.conn.execute(
                        """SELECT c.text_content
                           FROM chunks_fts f JOIN chunks c ON c.rowid = f.rowid
                           WHERE chunks_fts MATCH ? AND c.chunk_type='exam_questions'
                           ORDER BY rank LIMIT 2""",
                        (" OR ".join(f'"{t}"*' for t in toks),)).fetchall()
                except sqlite3.OperationalError:
                    rows = []
        if not rows:
            return None
        return f"{c['name']} — exam questions", clip(
            "\n\n".join(clip(r["text_content"], 700) for r in rows), 2100)

    def _misconceptions(self, c) -> tuple[str, str] | None:
        rows = self.conn.execute(
            """SELECT misconception_text, correction_text FROM misconceptions
               WHERE concept_id=? LIMIT 3""", (c["id"],)).fetchall()
        if not rows:
            return None
        body = "\n\n".join("Myth: " + tidy(r["misconception_text"]) +
                           "\nReality: " + tidy(r["correction_text"]) for r in rows)
        return f"{c['name']} — misconceptions", clip(body, 1800)

    def _procedure(self, c) -> tuple[str, str] | None:
        row = self.conn.execute(
            "SELECT title, goal, steps_json, verification_step FROM procedures "
            "WHERE concept_id=? LIMIT 1", (c["id"],)).fetchone()
        if not row:
            want = set(norm_token(t) for t in raw_tokens(c["name"]))
            for cand in self.conn.execute(
                    "SELECT title, goal, steps_json, verification_step FROM procedures"):
                if want & set(norm_token(t) for t in raw_tokens(cand["title"])):
                    row = cand
                    break
        if not row:
            return None
        steps = _json_list(row["steps_json"])
        lines = [tidy(row["goal"])]
        for s in steps:
            if isinstance(s, dict):
                lines.append(f"{s.get('step_number','')}. {s.get('title','')}: "
                             f"{clip(str(s.get('instruction','')), 220)}")
            else:
                lines.append(f"• {clip(str(s), 220)}")
        if row["verification_step"]:
            lines.append("Check: " + tidy(row["verification_step"]))
        return row["title"], clip("\n".join(lines), 2000)

    @staticmethod
    def _name_match(term: str, name: str, strict: bool = True) -> bool:
        tt = set(norm_token(t) for t in raw_tokens(term) if t not in STOP)
        nt = set(norm_token(t) for t in raw_tokens(name) if t not in STOP)
        if not tt or not tt.issubset(nt):
            return False
        return len(nt) <= len(tt) + 1 if strict else True

    def _format_comparison(self, row, a, b) -> tuple[str, str]:
        parts = re.split(r"\s+vs\.?\s+", row["title"], maxsplit=1, flags=re.I)
        label_a = parts[0].strip() if len(parts) == 2 else a["name"]
        label_b = parts[1].strip() if len(parts) == 2 else b["name"]
        lines = [tidy(row["shared_aspect"])]
        for d in _json_list(row["key_differences_json"]):
            if isinstance(d, dict):
                lines.append(f"• {d.get('criterion','')}: "
                             f"{label_a} — {clip(str(d.get('concept_a_val','')), 120)}; "
                             f"{label_b} — {clip(str(d.get('concept_b_val','')), 120)}")
        if row["common_confusion"]:
            lines.append("Common confusion: " + tidy(row["common_confusion"]))
        if row["rule_of_thumb"]:
            lines.append("Rule of thumb: " + tidy(row["rule_of_thumb"]))
        return row["title"], clip("\n".join(lines), 1900)

    def _compare(self, q: str) -> tuple[str, str] | None:
        parts = RE_COMPARE.split(q, maxsplit=1)
        if len(parts) < 3:
            return None
        pair = re.split(r"\s+(?:and|&|vs\.?|versus|to|with)\s+", parts[2].strip(), maxsplit=1)
        if len(pair) < 2:
            return None
        left, right = pair[0].strip(), pair[1].strip()

        best, best_score = None, 0.0
        for row in self.conn.execute("SELECT * FROM comparisons").fetchall():
            a = self._concept(row["concept_a_id"])
            b = self._concept(row["concept_b_id"])
            if not a or not b:
                continue
            lset = set(norm_token(t) for t in raw_tokens(left))
            rset = set(norm_token(t) for t in raw_tokens(right))
            tset = set(norm_token(t) for t in raw_tokens(row["title"]))
            score = 0.0
            if lset and lset.issubset(tset):
                score += 2
            if rset and rset.issubset(tset):
                score += 2
            if self._name_match(left, a["name"]) and self._name_match(right, b["name"]):
                score += 1.5
            elif self._name_match(left, b["name"]) and self._name_match(right, a["name"]):
                score += 1.5
            if score > best_score:
                best, best_score = (row, a, b), score
        if best and best_score >= 2:
            return self._format_comparison(*best)

        a = self._exact(left) or self.best(left)
        b = self._exact(right) or self.best(right)
        if not a or not b:
            return None
        body = (f"{a['name']}: {clip(a['summary_definition'], 500)}\n\n"
                f"{b['name']}: {clip(b['summary_definition'], 500)}")
        return f"{a['name']} vs {b['name']}", clip(body, 1600)

    def _related(self, cid: str) -> list[str]:
        rows = self.conn.execute(
            """SELECT c.name FROM relationships r JOIN concepts c ON c.id = r.target_concept_id
               WHERE r.source_concept_id=?
               ORDER BY CASE r.relationship_type
                   WHEN 'prerequisite_of' THEN 0 WHEN 'depends_on' THEN 1 ELSE 2 END,
                   r.weight DESC LIMIT 6""", (cid,)).fetchall()
        out = []
        for r in rows:
            if r["name"] not in out:
                out.append(r["name"])
        return out

    def _miss(self, q: str) -> str:
        hints = []
        for cid in self.candidates(q, 12):
            c = self._concept(cid)
            if not c or self.LOW_QUALITY.search(c["name"]) or c["name"] in hints:
                continue
            hints.append(c["name"])
            if len(hints) == 3:
                break
        tail = ("\n\nRelated topics: " + " · ".join(hints)) if hints else ""
        return ("I don't have a confident answer for that yet.\n\n"
                "Try a concept name (“photosynthesis”), a command (“lesson notes on osmosis”, "
                "“past questions on algebra”, “compare speed and velocity”, “John 3:16”), "
                "or browse with Tools → Library." + tail)

    # ------------------------------------------------------------- library
    def domains(self) -> list[tuple[str, str, int]]:
        rows = self.conn.execute(
            """SELECT d.id, d.name, COUNT(c.id) AS n
               FROM domains d LEFT JOIN concepts c ON c.domain_id = d.id
               GROUP BY d.id ORDER BY d.sort_order""").fetchall()
        return [(r["id"], r["name"], r["n"]) for r in rows]

    def categories(self, domain_id: str) -> list[tuple[str, str, int]]:
        rows = self.conn.execute(
            """SELECT k.id, k.name, COUNT(c.id) AS n
               FROM categories k LEFT JOIN concepts c ON c.category_id = k.id
               WHERE k.domain_id=? GROUP BY k.id ORDER BY k.sort_order""", (domain_id,)).fetchall()
        return [(r["id"], r["name"], r["n"]) for r in rows]

    def concepts_in(self, category_id: str, limit: int = 400) -> list[tuple[str, str]]:
        rows = self.conn.execute(
            "SELECT id, name FROM concepts WHERE category_id=? ORDER BY name LIMIT ?",
            (category_id, limit)).fetchall()
        return [(r["id"], r["name"]) for r in rows]

    def concept_by_id(self, cid: str):
        return self._concept(cid)

    def answer_by_id(self, cid: str) -> tuple[str, str]:
        c = self._concept(cid)
        if not c:
            return "", self._miss("")
        self._remember(c)
        return self._rich(c)
