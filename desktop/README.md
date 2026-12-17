# Kuzmix AI — Windows edition

The **same Kuzmix AI experience** as the Android app, running natively on
Windows: identical screens, orange-on-dark design, bottom navigation, offline
knowledge core and Text-to-Speech with a voice picker.

Native **PySide6 (Qt)** — no web app, no Electron, no internet.

## Screens (mirrors the Android app)

- **Home** — greeting, offline badge, search, quick actions, recent chats, study plan
- **Chats** — every conversation, open or start a new one
- **Chat** — assistant/user bubbles, offline answers from the knowledge core
- **Tools** — Image Generator (honest "model not installed"), **Text to Speech**
  (voice picker, speed, pitch, save WAV), Summarizer, Translator, Grammar Check
- **Profile** — avatar, plan chip, real chat count, offline engine card,
  Account / Appearance (Dark · Light · System) / Language / Notifications /
  Privacy / Data / AI Model / About

## Run from source

```bat
python desktop\kuzmix_desktop.py
```

## Build the installer

```bat
installer\build_installer.bat
```

Produces **`dist\Kuzmix AI Setup.exe`** — one file, with Desktop + Start Menu
shortcuts and an entry in Settings → Apps.

The setup installs to `%LOCALAPPDATA%\Programs\Kuzmix AI`. Chat history lives in
`%APPDATA%\KuzmixAI\chats.json`.
