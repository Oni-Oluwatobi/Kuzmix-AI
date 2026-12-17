import sqlite3
from pathlib import Path

FAQ_SQL = "select count(*) from concepts where id like 'c_faq_%'"

for label, path in [
    ("bundle", Path("dist/Kuzmix AI/_internal/assets/kuzmix_knowledge.sqlite")),
    ("installed", Path.home() / "AppData/Local/Programs/Kuzmix AI/_internal/assets/kuzmix_knowledge.sqlite"),
    ("source", Path("app/src/main/assets/kuzmix_knowledge.sqlite")),
]:
    if not path.exists():
        print(label, "missing")
        continue
    c = sqlite3.connect(str(path))
    concepts = c.execute("select count(*) from concepts").fetchone()[0]
    faq = c.execute(FAQ_SQL).fetchone()[0]
    verses = c.execute("select count(*) from bible_verses").fetchone()[0]
    print(f"{label}: concepts={concepts} faq={faq} verses={verses}")
    c.close()
