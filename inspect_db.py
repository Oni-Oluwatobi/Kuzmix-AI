import sqlite3, json, sys, os

db = r"app/src/main/assets/kuzmix_knowledge.sqlite"
print("db exists:", os.path.exists(db), "size MB:", round(os.path.getsize(db)/1e6, 1) if os.path.exists(db) else None)
c = sqlite3.connect(db)
tables = [r[0] for r in c.execute("select name from sqlite_master where type='table'")]
print("tables:", tables)
for t in tables:
    try:
        n = c.execute(f"select count(*) from {t}").fetchone()[0]
        print(f"  {t}: {n} rows")
    except Exception as e:
        print("  err", t, e)
for t in ("concepts", "subjects"):
    if t in tables:
        sql = c.execute("select sql from sqlite_master where name=?", (t,)).fetchone()[0]
        print(f"\n{t} schema:\n{sql}")
        cols = [d[1] for d in c.execute(f"PRAGMA table_info({t})")]
        print("cols:", cols)
        row = c.execute(f"select * from {t} limit 1").fetchone()
        print("sample:", str(row)[:500])
