import sqlite3

db = "app/src/main/assets/kuzmix_knowledge.sqlite"
c = sqlite3.connect(db)

for t in ("knowledge_fts", "chunks_fts", "aliases", "knowledge_records", "chunks", "domains", "categories", "topics"):
    sql = c.execute("select sql from sqlite_master where name=?", (t,)).fetchone()[0]
    print(f"\n### {t}\n{sql}")
    cols = [d[1] for d in c.execute(f"PRAGMA table_info({t})")]
    print("cols:", cols)
    try:
        rows = c.execute(f"select * from {t} limit 2").fetchall()
        for r in rows:
            print("row:", str(r)[:400])
    except Exception as e:
        print("sample err:", e)

print("\n### domains")
for r in c.execute("select * from domains"):
    print(r)
print("\n### categories (first 20)")
for r in c.execute("select * from categories limit 20"):
    print(r)
print("\n### topics (first 10)")
for r in c.execute("select * from topics limit 10"):
    print(r)
print("\n### knowledge_fts rowid range")
print(c.execute("select min(rowid), max(rowid), count(*) from knowledge_fts").fetchone())
print("### concepts with highest rowid")
print(c.execute("select rowid, id, name from concepts order by rowid desc limit 3").fetchall())
