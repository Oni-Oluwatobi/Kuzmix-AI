import sqlite3
c = sqlite3.connect("app/src/main/assets/kuzmix_knowledge.sqlite")
for t in ["bible_verses","misconceptions","comparisons","procedures","disambiguations","knowledge_records","chunks"]:
    print("###", t)
    print(c.execute("select sql from sqlite_master where name=?", (t,)).fetchone()[0][:700])
    print("rows:", c.execute(f"select count(*) from {t}").fetchone()[0])
    r = c.execute(f"select * from {t} limit 1").fetchone()
    print("sample:", str(r)[:300])
print("### record types")
print(c.execute("select record_type, count(*) from knowledge_records group by 1 order by 2 desc").fetchall())
print("### chunk types")
print(c.execute("select chunk_type, count(*) from chunks group by 1 order by 2 desc").fetchall())
print("### bible sample")
print(c.execute("select * from bible_verses limit 2").fetchall())
