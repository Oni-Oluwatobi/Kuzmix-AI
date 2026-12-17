"""Verify the rebuilt Android APK contents."""
import sqlite3
import tempfile
import zipfile
from pathlib import Path

APK = Path("app/build/outputs/apk/debug/app-debug.apk")
z = zipfile.ZipFile(APK)
dex = b"".join(z.read(n) for n in z.namelist() if n.endswith(".dex"))
manifest = z.read("AndroidManifest.xml")

checks = {
    "TextToSpeechViewModel": b"TextToSpeechViewModel" in dex,
    "StudyReminderReceiver": b"StudyReminderReceiver" in dex,
    "CodeAssistant removed": b"CodeAssistantScreen" not in dex,
    "QuickTools (math/summarise)": b"QuickTools" in dex,
    "OnlineKnowledge (wiki/weather)": b"OnlineKnowledge" in dex,
    "OnlineConfig flag": b"OnlineConfig" in dex,
    "Online knowledge label": b"Online knowledge" in dex,
    "version 2.0.6 in manifest": "2.0.6".encode("utf-16-le") in manifest,
    "INTERNET permission": "android.permission.INTERNET".encode("utf-16-le") in manifest,
}
for k, v in checks.items():
    print(f"  {'OK ' if v else 'MISSING'}  {k}")

data = z.read("assets/kuzmix_knowledge.sqlite")
with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as f:
    f.write(data)
    tmp = f.name
c = sqlite3.connect(tmp)
concepts = c.execute("select count(*) from concepts").fetchone()[0]
faq = c.execute("select count(*) from concepts where id like 'c_faq_%'").fetchone()[0]
verses = c.execute("select count(*) from bible_verses").fetchone()[0]
chunks = c.execute("select count(*) from chunks").fetchone()[0]
c.close()
Path(tmp).unlink()
print(f"\n  APK size: {APK.stat().st_size/1e6:.1f} MB")
print(f"  DB: concepts={concepts}  FAQ={faq}  verses={verses}  chunks={chunks}")
print("  DB size in APK: %.1f MB" % (len(data)/1e6))
