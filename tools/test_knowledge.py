"""Deep retrieval + integrity test for the offline knowledge core.

Usage: python tools/test_knowledge.py
Exit code 0 = all checks passed.
"""
import json
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "app", "src", "main", "assets", "kuzmix_knowledge.sqlite")

STOP = {
    "a","an","the","of","in","on","to","for","and","or","is","are","was","were",
    "be","been","it","its","this","that","these","those","do","does","did","can",
    "could","will","would","should","may","might","must","you","your","i","me",
    "my","we","our","they","them","what","which","who","how","when","where","why",
    "please","tell","give","show","about","with","as","at","by","from","not","no",
    "yes","kuzmix","explain","define","mean","meaning",
}


def tokens(text):
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 1 and t not in STOP]


def main():
    if not os.path.exists(DB):
        print("FAIL: database missing")
        return 1
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    failures = []

    # ---------------- integrity ----------------
    print("== integrity ==")
    fk = c.execute("PRAGMA foreign_key_check").fetchall()
    print(f"foreign_key_check violations: {len(fk)}")
    if fk:
        failures.append(f"{len(fk)} foreign key violations")

    integ = c.execute("PRAGMA integrity_check").fetchone()[0]
    print(f"integrity_check: {integ}")
    if integ != "ok":
        failures.append("integrity_check failed")

    for table in ("concepts", "knowledge_records", "knowledge_fts", "aliases", "chunks"):
        n = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table:20s} {n:>,} rows")

    orphan_fts = c.execute(
        """SELECT COUNT(*) FROM knowledge_fts f
           WHERE f.concept_id IS NOT NULL
             AND NOT EXISTS (SELECT 1 FROM concepts c WHERE c.id=f.concept_id)"""
    ).fetchone()[0]
    print(f"FTS rows pointing to missing concepts: {orphan_fts}")
    if orphan_fts:
        failures.append(f"{orphan_fts} orphan FTS rows")

    faq = c.execute("SELECT COUNT(*) FROM concepts WHERE id LIKE 'c_faq_%'").fetchone()[0]
    print(f"FAQ concepts: {faq}")
    if faq < 60:
        failures.append("FAQ corpus missing or incomplete")

    # ---------------- retrieval battery ----------------
    cases = [
        ("what is photosynthesis", {"photosynthesis"}),
        ("explain the law of demand", {"demand"}),
        ("how to study effectively", {"study"}),
        ("best way to memorise", {"memor", "study", "memory"}),
        ("exam anxiety tips", {"anxiety", "exam"}),
        ("what is jamb", {"jamb"}),
        ("how to save money", {"sav", "money"}),
        ("why is the sky blue", {"sky"}),
        ("why does ice float", {"ice"}),
        ("what is inflation", {"inflation"}),
        ("how do vaccines work", {"vaccine"}),
        ("phone battery draining fast", {"battery"}),
        ("what is phishing", {"phishing"}),
        ("first aid for burns", {"burn"}),
        ("how much water should i drink", {"water"}),
        ("what is machine learning", {"machine", "learning"}),
        ("is using ai cheating", {"cheat"}),
        ("tiers of government in nigeria", {"government", "tier"}),
        ("how to write a cv", {"cv"}),
        ("what is gdp", {"gdp"}),
        ("difference between weather and climate", {"weather", "climate"}),
        ("how to prepare for waec", {"waec"}),
        ("why do we dream", {"dream"}),
        ("how to improve english speaking", {"english", "speak"}),
        ("what is the rule of law", {"law"}),
        ("greenhouse effect", {"greenhouse"}),
        ("how to back up my phone", {"back"}),
        ("what causes thunder", {"thunder", "lightning"}),
        ("how to prepare for an interview", {"interview"}),
        ("what is democracy", {"democracy"}),
        # core (pre-existing) knowledge must still work
        ("what is osmosis", {"osmosis"}),
        ("newton's second law", {"newton", "law"}),
        ("what is an algorithm", {"algorithm"}),
        ("what is mitosis", {"mitosis"}),
    ]

    print("\n== retrieval ==")
    passed = 0
    for question, must in cases:
        toks = tokens(question)
        match = " OR ".join(f'"{t}"*' for t in toks)
        rows = c.execute(
            "SELECT concept_id, title FROM knowledge_fts WHERE knowledge_fts MATCH ? ORDER BY rank LIMIT 8",
            (match,),
        ).fetchall()
        titles = " | ".join(r["title"] for r in rows[:4]).lower()
        ok = bool(rows) and any(m in titles for m in must)
        if ok:
            passed += 1
        else:
            failures.append(f"retrieval miss: {question}")
        print(f"  [{'OK ' if ok else 'MISS'}] {question:44s} -> {rows[0]['title'] if rows else 'NO MATCH'}")

    print(f"\nretrieval: {passed}/{len(cases)} passed")

    # ---------------- report ----------------
    print("\n== result ==")
    if failures:
        for f in failures:
            print("  FAIL:", f)
        print(f"\n{len(failures)} failure(s)")
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
