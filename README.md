# Kuzmix AI

Offline study assistant for **Android** and **Windows**, powered by a bundled
knowledge core (SQLite + FTS5): 3,139 concepts, 7,700+ search records, 51k
lesson chunks, the King James Bible, and 103 curated answers to the questions
people ask most.

No internet is needed to get answers. Login/sync is optional; chats stay local.

---

## Android app

```bat
:: double-click, or:
kuzmix ai build.bat
```

- Tries an **offline** build first, falls back to online if a dependency is
  missing from the local Gradle cache.
- Output: `app\build\outputs\apk\debug\app-debug.apk`
  (also copied to `kuzmix ai v2.apk`).

Features: offline chat, quiz wizard, study guides, Bible lookup, math solver,
**Text to Speech with voice/speed/pitch and audio export**, appearance themes,
daily study reminders, and profile/settings.

## Windows desktop app

```bat
python desktop\kuzmix_desktop.py        :: run from source
desktop\build_windows.bat               :: build the .exe
```

- Native PySide6 (Qt) app — **not** a web app.
- Output: `dist\Kuzmix AI\Kuzmix AI.exe` with `assets\kuzmix_knowledge.sqlite`.
- Voice answers via Windows SAPI/WinRT with a voice picker; local chat history
  in `%APPDATA%\KuzmixAI\chats.json`.

See [desktop/README.md](desktop/README.md).

## Knowledge core

The database at `app/src/main/assets/kuzmix_knowledge.sqlite` is shared by both
apps. To add or refresh the curated FAQ answers:

```bat
python tools\add_faq_corpus.py      :: idempotent; backs up the DB first
python tools\test_knowledge.py      :: 34 retrieval checks + integrity checks
python tools\check_stemmer.py       :: word-form/spelling fold checks
```

The corpus lives in `knowledge/faq_corpus_*.json` — edit there, re-run the
script, and the app picks it up (Android re-copies on `DB_VERSION` bump; desktop
uses the file bundled at build time).

Retrieval upgrades: plural/verb stemming, British↔American spelling folding,
student shorthand (`maths`→`mathematics`, `bio`→`biology`), and rarity-weighted
term scoring.

## Release notes

- [v2.0.6](docs/release-notes-v2.0.6.md) — TTS, desktop edition, smarter knowledge model
- [v2.0.5](docs/release-notes-v2.0.5.md) — UI/UX fixes, working notifications
