"""Probe keyless, no-signup public APIs reachable from this machine."""
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "KuzmixAI/2.0 (research probe)"}


def get(url, timeout=8):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(200_000)
            return r.status, data
    except Exception as exc:
        return 0, str(exc).encode()


tests = {
    "Open-Meteo geocoding (Lagos)":
        "https://geocoding-api.open-meteo.com/v1/search?name=Lagos&count=1&language=en&format=json",
    "Open-Meteo weather (Lagos)":
        "https://api.open-meteo.com/v1/forecast?latitude=6.45&longitude=3.39&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
    "Frankfurter FX (USD base)":
        "https://api.frankfurter.app/latest?from=USD&to=NGN,EUR,GBP",
    "REST Countries (nigeria)":
        "https://restcountries.com/v3.1/name/nigeria?fields=name,capital,currencies,languages,population,region",
    "dictionaryapi.dev (photosynthesis)":
        "https://api.dictionaryapi.dev/api/v2/entries/en/photosynthesis",
    "MyMemory translate (en->fr)":
        "https://api.mymemory.translated.net/get?q=Good%20morning&langpair=en|fr",
    "Open Library search":
        "https://openlibrary.org/search.json?q=things+fall+apart&limit=1",
    "Wikipedia search":
        "https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=quantum&srlimit=1&format=json",
    "DuckDuckGo IA":
        "https://api.duckduckgo.com/?q=photosynthesis&format=json&no_html=1&skip_disambig=1",
    "Wikinews search":
        "https://en.wikinews.org/w/api.php?action=query&list=search&srsearch=nigeria&srlimit=1&format=json",
    "Open-Meteo air quality":
        "https://air-quality-api.open-meteo.com/v1/air-quality?latitude=6.45&longitude=3.39&current=pm2_5",
    "WorldTime (timezone)":
        "https://worldtimeapi.org/api/timezone/Africa/Lagos",
    "Frankfurter currencies":
        "https://api.frankfurter.app/currencies",
}

for name, url in tests.items():
    code, body = get(url)
    preview = body.decode("utf-8", "replace").replace("\n", " ")[:110]
    print(f"[{code:3}] {name:38s} {preview}")
