"""Optional online knowledge for the offline-first desktop app.

Wikipedia for general topics, Wikinews for "latest/current news" questions.
Only the query is sent; responses are size-capped, time-limited and carry
attribution. Disabled entirely by the Profile toggle.
"""

from __future__ import annotations

import html
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

USER_AGENT = "KuzmixAI/2.0 (offline-first assistant; +https://github.com/Oni-Oluwatobi/Kuzmix-AI)"
MAX_BYTES = 400_000
TIMEOUT = 7
_CACHE: dict[str, tuple[float, dict]] = {}
_TTL = 86_400

NEWS_RE = re.compile(r"\b(news|latest|current events?|happening|today|headlines?|breaking)\b", re.I)
Q_WORDS = re.compile(
    r"^(who is|who was|what is|what are|what was|tell me about|explain|define|"
    r"describe|give me|show me|how to (make|cook|bake|prepare|do|get|start|write|fix)|"
    r"how do (i|you|we) (make|cook|bake|prepare|do|get|start|write|fix)|"
    r"how to|how do i|how does|why is|why do)\s+", re.I)
CAPITAL_RE = re.compile(r"^(?:the )?capital (?:city )?of\s+(.+)$", re.I)


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status}")
        raw = resp.read(MAX_BYTES)
    return json.loads(raw.decode("utf-8", "replace"))


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _subject(query: str) -> str:
    q = Q_WORDS.sub("", query.strip())
    return re.sub(r"\s+", " ", q).strip(" ?.!")


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2}


def _pick_title(query: str) -> str | None:
    """Search Wikipedia and choose the result that actually matches the subject."""
    q = urllib.parse.quote(query[:200])
    data = _get_json("https://en.wikipedia.org/w/api.php?action=query&list=search"
                     f"&srsearch={q}&srlimit=6&format=json&origin=*")
    hits = data.get("query", {}).get("search", [])
    if not hits:
        return None

    subject = _subject(query)
    subj_norm = re.sub(r"[^a-z0-9 ]", "", subject.lower()).strip()
    subj_toks = _tokens(subject)
    q_toks = _tokens(query)
    capital_of = CAPITAL_RE.match(subject)
    country = capital_of.group(1).strip().lower() if capital_of else None

    best, best_score = None, -1.0
    for i, h in enumerate(hits):
        title = h.get("title") or ""
        t_norm = re.sub(r"[^a-z0-9 ]", "", title.lower()).strip()
        # "capital of Australia" must not return the country page itself.
        if country and t_norm == country:
            continue
        score = (6 - i) * 0.4
        if t_norm == subj_norm:
            score += 6.0
        elif t_norm in subj_norm or subj_norm in t_norm:
            score += 3.0
        score += 2.0 * len(_tokens(title) & subj_toks)
        score += 0.5 * len(_tokens(title) & q_toks)
        score -= min(len(title), 60) * 0.01          # prefer concise titles
        if "(" in title:                              # disambiguation pages
            score -= 0.5
        snippet = _tokens(_clean(h.get("snippet", "")))
        score += 0.4 * len(snippet & subj_toks)
        score += 0.4 * len(snippet & q_toks)
        # Titles padded with words the user never said ("Spring pancake") lose.
        score -= 0.5 * len(_tokens(title) - q_toks - subj_toks)
        if score > best_score:
            best, best_score = title, score
    return best


def summary(query: str) -> dict | None:
    key = "wp:" + query.strip().lower()[:200]
    cached = _CACHE.get(key)
    if cached and time.time() - cached[0] < _TTL:
        return cached[1]

    data = None
    # 1) Direct title first ("Elon Musk" resolves without search noise).
    subject = _subject(query)
    if subject and len(subject.split()) <= 6:
        try:
            page = urllib.parse.quote(subject.replace(" ", "_"), safe="")
            candidate = _get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{page}")
            if candidate.get("type") not in ("disambiguation", None) and candidate.get("extract"):
                data = candidate
        except Exception:
            data = None

    # 2) Search + best-title selection.
    if data is None:
        try:
            title = _pick_title(query)
            if not title:
                return None
            page = urllib.parse.quote(title.replace(" ", "_"), safe="")
            data = _get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{page}")
        except Exception:
            return None

    extract = _clean(data.get("extract", ""))
    if len(extract) < 40:
        return None
    result = {
        "title": data.get("title") or title,
        "extract": extract,
        "description": _clean(data.get("description", "")),
        "url": (data.get("content_urls", {}).get("desktop", {}) or {}).get("page")
        or f"https://en.wikipedia.org/wiki/{page}",
    }
    _CACHE[key] = (time.time(), result)
    return result


def news(query: str, limit: int = 3) -> tuple[str, str] | None:
    """Wikinews headlines for current-events questions."""
    try:
        q = urllib.parse.quote(_subject(query)[:120] or "news")
        data = _get_json("https://en.wikinews.org/w/api.php?action=query&list=search"
                         f"&srsearch={q}&srlimit={limit}&format=json&origin=*")
        hits = data.get("query", {}).get("search", [])
    except Exception:
        return None
    if not hits:
        return None
    lines = [f"Latest headlines (Wikinews, {datetime.now(timezone.utc):%d %b %Y}):"]
    for h in hits[:limit]:
        title = _clean(h.get("title", ""))
        snippet = _clean(h.get("snippet", ""))
        url = "https://en.wikinews.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
        lines.append(f"• {title} — {snippet}\n  {url}")
    lines.append("\nSource: Wikinews — CC BY 2.5")
    return "Current events", "\n".join(lines)


def capital_answer(query: str) -> tuple[str, str] | None:
    """Direct answer for “capital of X” (avoids returning the country page)."""
    m = CAPITAL_RE.match(_subject(query))
    if not m:
        return None
    country = m.group(1).strip()
    try:
        page = urllib.parse.quote(country.replace(" ", "_"), safe="")
        data = _get_json("https://en.wikipedia.org/w/api.php?action=query&prop=extracts"
                         "&explaintext=1&redirects=1&format=json&origin=*"
                         f"&titles={page}")
        pages = data.get("query", {}).get("pages", {})
        text = next(iter(pages.values()), {}).get("extract", "") or ""
    except Exception:
        return None
    patterns = (
        r"([A-Z][A-Za-z .'\-]{1,40}?) is (?:the )?(?:nation'?s |national |country'?s |federal )?capital",
        r"capital (?:city )?(?:of [A-Z][\w\s]+ )?is ([A-Z][A-Za-z .'\-]{1,40})",
    )
    hit = None
    for pattern in patterns:
        hit = re.search(pattern, text)
        if hit:
            break
    if not hit:
        return None
    capital = hit.group(1).strip().rstrip(".")
    url = f"https://en.wikipedia.org/wiki/{page}"
    body = (f"The capital of {country.title()} is {capital}.\n\n"
            f"Source: Wikipedia — {url}\nLicence: CC BY-SA 4.0")
    return f"Capital of {country.title()}", body


# --- keyless utilities: weather (Open-Meteo), dictionary, translation ------
WEATHER_CODES = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "freezing fog", 51: "light drizzle", 53: "drizzle",
    55: "dense drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 80: "rain showers",
    81: "rain showers", 82: "violent rain showers", 95: "thunderstorm",
    96: "thunderstorm with hail", 99: "thunderstorm with hail",
}
CITIES = {
    "lagos": (6.455, 3.384), "abuja": (9.076, 7.399), "kano": (12.00, 8.52),
    "port harcourt": (4.78, 7.01), "ibadan": (7.38, 3.95), "benin city": (6.34, 5.62),
    "enugu": (6.44, 7.50), "kaduna": (10.52, 7.44), "london": (51.51, -0.13),
    "new york": (40.71, -74.01), "paris": (48.86, 2.35), "dubai": (25.20, 55.27),
    "johannesburg": (-26.20, 28.05), "accra": (5.60, -0.19), "nairobi": (-1.29, 36.82),
    "cairo": (30.04, 31.24), "tokyo": (35.68, 139.69), "delhi": (28.61, 77.21),
    "mumbai": (19.08, 72.88), "toronto": (43.65, -79.38), "sydney": (-33.87, 151.21),
    "houston": (29.76, -95.37), "atlanta": (33.75, -84.39), "china": (39.90, 116.40),
}
LANG_CODES = {
    "english": "en", "french": "fr", "spanish": "es", "german": "de",
    "portuguese": "pt", "italian": "it", "arabic": "ar", "chinese": "zh-CN",
    "mandarin": "zh-CN", "japanese": "ja", "korean": "ko", "russian": "ru",
    "hindi": "hi", "yoruba": "yo", "igbo": "ig", "hausa": "ha", "swahili": "sw",
    "turkish": "tr", "dutch": "nl", "greek": "el", "hebrew": "he", "polish": "pl",
    "indonesian": "id", "malay": "ms", "thai": "th", "vietnamese": "vi",
    "filipino": "tl", "persian": "fa", "urdu": "ur", "bengali": "bn",
}


def weather(city: str) -> tuple[str, str] | None:
    key = re.sub(r"[^a-z ]", "", city.lower()).strip()
    if not key:
        return None
    latlon = CITIES.get(key)
    if not latlon:
        try:
            geo = urllib.parse.quote(key)
            data = _get_json("https://geocoding-api.open-meteo.com/v1/search"
                             f"?name={geo}&count=1&language=en&format=json")
            hit = (data.get("results") or [None])[0]
            if not hit:
                return None
            latlon = (hit["latitude"], hit["longitude"])
        except Exception:
            return None
    try:
        lat, lon = latlon
        data = _get_json(
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={lat}&longitude={lon}&current=temperature_2m,"
            "relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m")
        cur = data.get("current", {})
        code = int(cur.get("weather_code", -1))
        desc = WEATHER_CODES.get(code, "current conditions")
        body = (f"{city.title()}: {desc}, {cur.get('temperature_2m')}°C "
                f"(feels like {cur.get('apparent_temperature')}°C), "
                f"humidity {cur.get('relative_humidity_2m')}%, "
                f"wind {cur.get('wind_speed_10m')} km/h.\n\n"
                "Source: Open-Meteo (open-meteo.com) — free, no API key")
        return f"Weather — {city.title()}", body
    except Exception:
        return None


def dictionary(word: str) -> tuple[str, str] | None:
    w = re.sub(r"[^A-Za-z\-']", "", word)
    if not w:
        return None
    try:
        data = _get_json(f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(w)}")
        entry = data[0]
        lines = []
        for meaning in entry.get("meanings", [])[:3]:
            pos = meaning.get("partOfSpeech", "")
            defn = (meaning.get("definitions") or [{}])[0]
            text = defn.get("definition", "")
            if text:
                lines.append(f"({pos}) {text}")
        if not lines:
            return None
        return f"Meaning of “{w}”", "\n".join(lines) + "\n\nSource: Free Dictionary API (dictionaryapi.dev)"
    except Exception:
        return None


def translate(text: str, target_lang: str, source_lang: str = "en") -> tuple[str, str] | None:
    text = text.strip()
    code = LANG_CODES.get(target_lang.lower().strip(), target_lang.lower().strip())
    if not text or not code or code == source_lang:
        return None
    try:
        q = urllib.parse.quote(text[:4500])
        data = _get_json("https://api.mymemory.translated.net/get"
                         f"?q={q}&langpair={source_lang}|{code}")
        out = ((data.get("responseData") or {}).get("translatedText") or "").strip()
        if not out or "MYMEMORY WARNING" in out.upper():
            return None
        return f"Translated to {target_lang.title()}", out + "\n\nSource: MyMemory Translation (mymemory.translated.net)"
    except Exception:
        return None


def ddg(query: str) -> tuple[str, str] | None:
    """Secondary online source: DuckDuckGo Instant Answers."""
    try:
        q = urllib.parse.quote(query[:200])
        data = _get_json("https://api.duckduckgo.com/?format=json&no_html=1&no_redirect=1"
                         f"&skip_disambig=1&q={q}")
    except Exception:
        return None
    heading = _clean(data.get("Heading") or "")
    abstract = _clean(data.get("AbstractText") or "")
    url = data.get("AbstractURL") or ""
    if len(abstract) < 40:
        for topic in (data.get("RelatedTopics") or [])[:4]:
            if isinstance(topic, dict) and len(_clean(topic.get("Text") or "")) > 40:
                abstract = _clean(topic.get("Text"))
                url = topic.get("FirstURL") or url
                heading = heading or query.title()
                break
    if len(abstract) < 40:
        return None
    body = abstract
    if url:
        body += f"\n\nSource: DuckDuckGo Instant Answer — {url}"
    return heading or query.title(), body


def answer(query: str) -> tuple[str, str] | None:
    cap = capital_answer(query)
    if cap:
        return cap
    if NEWS_RE.search(query):
        got = news(query)
        if got:
            return got
    hit = summary(query)
    if hit:
        body = hit["extract"]
        if hit["description"]:
            body = f"{body}\n\n({hit['description']})"
        body += f"\n\nSource: Wikipedia — {hit['url']}\nLicence: CC BY-SA 4.0"
        return hit["title"], body
    return ddg(query)
