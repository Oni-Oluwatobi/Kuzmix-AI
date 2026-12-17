import sqlite3
c=sqlite3.connect("app/src/main/assets/kuzmix_knowledge.sqlite")
for t in ["relationships","disambiguations","topics","knowledge_records"]:
    print("###",t, c.execute(f"select count(*) from {t}").fetchone()[0])
    print(c.execute("select sql from sqlite_master where name=?", (t,)).fetchone()[0][:500])
    print("sample:", c.execute(f"select * from {t} limit 1").fetchone())
print("### rel types")
print(c.execute("select relationship_type, count(*) from relationships group by 1 order by 2 desc limit 8").fetchall())
