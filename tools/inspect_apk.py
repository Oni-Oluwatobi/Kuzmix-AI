"""Inspect the built APK: code markers, version, and the bundled knowledge DB."""
import io
import os
import sqlite3
import tempfile
import zipfile
from pathlib import Path

APK = Path("app/build/outputs/apk/debug/app-debug.apk")
if not APK.exists():
    APK = Path("kuzmix ai v2.apk")
print("APK:", APK, f"{APK.stat().st_size/1e6:.1f} MB", APK.stat().st_mtime)

z = zipfile.ZipFile(APK)
names = z.namelist()
dex = b"".join(z.read(n) for n in names if n.endswith(".dex"))

checks = {
    "TTS route (text_to_speech)": b"text_to_speech",
    "TTS screen class": b"TextToSpeechViewModel",
    "Library? (desktop only)": b"LibraryPage",
    "Code Assistant removed": b"CodeAssistantScreen",
    "Stemmer (normalizeToken)": b"normalizeToken",
    "Reminder receiver": b"StudyReminderReceiver",
    "Version 2.0.6 string": b"2.0.6",
    "Version 2.0.5 string": b"2.0.5",
}
for label, needle in checks.items():
    present = needle in dex
    if label == "Code Assistant removed":
        print(f"  {label:32s}: {'YES (good)' if not present else 'NO - still present!'}")
    elif label == "Library? (desktop only)":
        print(f"  {label:32s}: {'present' if present else 'absent (expected)'}")
    else:
        print(f"  {label:32s}: {'present' if present else 'MISSING'}")

# bundled database
candidates = [n for n in names if n.endswith("kuzmix_knowledge.sqlite")]
print("\nbundled DB entries:", candidates)
if candidates:
    data = z.read(candidates[0])
    print(f"  size: {len(data)/1e6:.1f} MB")
    with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as f:
        f.write(data)
        tmp = f.name
    try:
        c = sqlite3.connect(tmp)
        print("  concepts:", c.execute("select count(*) from concepts").fetchone()[0])
        print("  FAQ concepts:", c.execute("select count(*) from concepts where id like 'c_faq_%'").fetchone()[0])
        print("  nigerian history present:",
              c.execute("select count(*) from concepts where name='History of Nigeria'").fetchone()[0] == 1)
        print("  bible verses:", c.execute("select count(*) from bible_verses").fetchone()[0])
        print("  chunks:", c.execute("select count(*) from chunks").fetchone()[0])
    finally:
        c.close()
        os.unlink(tmp)

# asset DB on disk (source of truth now)
src = Path("app/src/main/assets/kuzmix_knowledge.sqlite")
if src.exists():
    c = sqlite3.connect(src)
    print("\nsource DB on disk:", f"{src.stat().st_size/1e6:.1f} MB")
    print("  concepts:", c.execute("select count(*) from concepts").fetchone()[0])
    print("  FAQ concepts:", c.execute("select count(*) from concepts where id like 'c_faq_%'").fetchone()[0])
    print("  nigerian history present:",
          c.execute("select count(*) from concepts where name='History of Nigeria'").fetchone()[0] == 1)
    c.close()
