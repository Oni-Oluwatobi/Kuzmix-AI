# Kuzmix AI v2.0.5 — Release Notes

## UI & UX fixes

- **Appearance picker (Dark / Light / System)** — the whole row is now tappable,
  not just the small radio circle; larger touch targets with proper spacing.
- **Profile stats are real** — the fake `Projects 12 · Chats 48 · Tools Used 15`
  row was replaced with live data: **Chats** (from your local database),
  **Concepts** (3,036), **Engine** (Local).
- **Version shown correctly** — About row and About dialog now read the real
  version from the app package (was hardcoded `v2.0.0`).
- **Header overlap fixed** — Profile and Home headers use weighted layout with
  ellipsis so long names/emails can't collide with the avatar.
- **Double top spacing removed** — the four main tabs (Home, Chats, Tools,
  Profile) no longer stack the system status-bar inset on top of an extra
  32dp padding.
- **Chat composer fixed** — the keyboard inset was applied twice, floating the
  message composer a full keyboard height too high.
- **"More tools are on the way." snackbar** — was rendered at zero height and
  never visible; it now appears properly at the bottom of the Tools screen.

## Features that now actually work

- **Notifications** — the Profile toggle schedules a real daily study reminder
  (6:00 PM local). Asks for notification permission on Android 13+, survives
  reboot, and tapping the notification opens the app. Shows "Daily at 6:00 PM"
  when enabled.
- **Code Assistant → My Projects** — the tab now lists every saved code session
  from the database; tap one to reopen the conversation. Includes an empty
  state.
- **Translator** — no longer opens the Image Generator by mistake; opens a
  translation chat instead.
- **Image Generator** — honest behavior: Generate is disabled until you type a
  prompt, and the screen states that an on-device image model is required.
- **Language** — the dialog now gives the exact steps to change the language
  (Android Settings → Apps → Kuzmix AI → Language).
- **Offline badge** — "Local AI · Offline Ready" now reflects the real engine
  state instead of being hardcoded.

## Privacy

- **Neutral fallback identity** — the app no longer defaults to the developer's
  name/email ("Oni Oluwatobi / thekreadivegalaxy@gmail.com"); users without a
  display name now see "Student" with a proper avatar fallback.

## Maintenance

- `KuzmixDivider` rendered at zero width (modifier-order bug) — fixed.
- `versionCode 6`, `versionName 2.0.5`.
