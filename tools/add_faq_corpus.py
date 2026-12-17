"""Insert the curated FAQ corpus into kuzmix_knowledge.sqlite.

Safe to re-run: existing FAQ rows (ids starting with `c_faq_`, the FAQ
category/topic and their FTS/alias/chunk rows) are replaced.

Usage:  python tools/add_faq_corpus.py [--db PATH]
"""
import hashlib
import json
import os
import re
import sqlite3
import sys
import shutil
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB = os.path.join(ROOT, "app", "src", "main", "assets", "kuzmix_knowledge.sqlite")
CORPUS_FILES = [
    os.path.join(ROOT, "knowledge", "faq_corpus_study.json"),
    os.path.join(ROOT, "knowledge", "faq_corpus_ai_science.json"),
    os.path.join(ROOT, "knowledge", "faq_corpus_life.json"),
    os.path.join(ROOT, "knowledge", "faq_corpus_extra.json"),
    os.path.join(ROOT, "knowledge", "faq_corpus_nigeria_extra.json"),
    os.path.join(ROOT, "knowledge", "faq_corpus_world.json"),
]

DOMAIN_ID = "practical_life"
CATEGORY_NAMES = {
    "study": "Study Skills and Exam Success",
    "ai": "Artificial Intelligence Literacy",
    "science": "Everyday Science Explained",
    "health": "Health and First Aid Basics",
    "money": "Money, Budgeting and Personal Finance",
    "tech": "Everyday Technology and Safety",
    "nigeria": "Nigeria Civics, Exams and Citizenship",
    "career": "Careers, Jobs and Further Study",
    "world": "World History, Geography and Politics",
    "sports": "Sports and Games",
    "culture": "Culture, Arts and Ideas",
}

GROUP_DOMAINS = {
    "world": "society_culture",
    "sports": "creative_arts",
    "culture": "creative_arts",
}


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:70]


def content_hash(*parts):
    h = hashlib.sha256()
    for p in parts:
        h.update((p or "").encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:40]


def main():
    db = DEFAULT_DB
    if "--db" in sys.argv:
        db = sys.argv[sys.argv.index("--db") + 1]
    if not os.path.exists(db):
        sys.exit(f"DB not found: {db}")

    backup = db + f".bak-{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copy2(db, backup)
    print(f"backup: {backup}")

    entries = []
    for path in CORPUS_FILES:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        print(f"loaded {len(data):3d} entries from {os.path.basename(path)}")
        entries.extend(data)

    seen = set()
    unique = []
    for e in entries:
        key = slug(e["name"])
        if key in seen:
            print(f"  skipping duplicate: {e['name']}")
            continue
        seen.add(key)
        if e["group"] not in CATEGORY_NAMES:
            sys.exit(f"unknown group {e['group']} for {e['name']}")
        unique.append(e)
    entries = unique

    c = sqlite3.connect(db)
    cur = c.cursor()

    # ---------- category + topic per group ----------
    cats = {}
    domain_names = {}
    for group, cat_name in CATEGORY_NAMES.items():
        cat_id = f"cat_faq_{group}"
        group_domain = GROUP_DOMAINS.get(group, DOMAIN_ID)
        cur.execute(
            """INSERT INTO categories (id, domain_id, name, slug, description, sort_order)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(id) DO UPDATE SET name=excluded.name, description=excluded.description""",
            (cat_id, group_domain, cat_name, f"faq-{group}",
             f"Frequently asked questions and practical guidance about {cat_name.lower()}.", 500),
        )
        topic_id = f"top_faq_{group}"
        cur.execute(
            """INSERT INTO topics (id, category_id, name, slug, description)
               VALUES (?,?,?,?,?)
               ON CONFLICT(id) DO UPDATE SET name=excluded.name""",
            (topic_id, cat_id, f"{cat_name} — Common Questions", f"faq-{group}-common",
             "Short, accurate answers to the questions people ask most."),
        )
        cats[group] = (cat_id, topic_id)
        domain_names[group] = cur.execute(
            "SELECT name FROM domains WHERE id=?", (group_domain,)).fetchone()[0]

    # ---------- remove previous FAQ rows ----------
    cur.execute("DELETE FROM knowledge_fts WHERE concept_id LIKE 'c_faq_%'")
    cur.execute("DELETE FROM aliases WHERE concept_id LIKE 'c_faq_%'")
    cur.execute("DELETE FROM knowledge_records WHERE concept_id LIKE 'c_faq_%'")
    cur.execute("DELETE FROM chunks_fts WHERE rowid IN (SELECT rowid FROM chunks WHERE concept_id LIKE 'c_faq_%')")
    cur.execute("DELETE FROM chunks WHERE concept_id LIKE 'c_faq_%'")
    cur.execute("DELETE FROM concepts WHERE id LIKE 'c_faq_%'")

    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    for e in entries:
        key = slug(e["name"])
        cid = f"c_faq_{e['group']}_{key}"
        cat_id, topic_id = cats[e["group"]]
        cat_name = CATEGORY_NAMES[e["group"]]
        group_domain = GROUP_DOMAINS.get(e["group"], DOMAIN_ID)
        group_domain_name = domain_names[e["group"]]
        aliases = [a for a in e.get("aliases", []) if a]
        keywords = e.get("keywords", [])
        chash = content_hash(e["name"], e["answer"], e["explanation"])

        cur.execute(
            """INSERT INTO concepts (
                   id, topic_id, category_id, domain_id, name, canonical_name_normalized,
                   summary_definition, primary_explanation, key_properties_json,
                   applications_json, prerequisites_json, difficulty_level,
                   confidence_score, provenance_type, source_id, content_hash,
                   created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (cid, topic_id, cat_id, group_domain, e["name"],
             " ".join(e["name"].lower().split()),
             e["answer"], e["explanation"],
             json.dumps(keywords), json.dumps([]), json.dumps([]),
             "introductory", 0.95, "practical_guideline", None, chash, now, now),
        )

        # Definition + FAQ records (both searchable, matching the corpus pattern)
        for rtype, title, content in (
            ("definition", f"Definition of {e['name']}", e["answer"]),
            ("FAQ", e["name"], e["explanation"]),
        ):
            rec_id = f"rec_{cid}_{rtype.lower()}"
            cur.execute(
                """INSERT INTO knowledge_records
                       (id, concept_id, record_type, title, content, structured_payload_json,
                        confidence_score, provenance_type, source_id, content_hash, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (rec_id, cid, rtype, title, content, None, 0.95,
                 "practical_guideline", None, chash, now),
            )
            cur.execute(
                """INSERT INTO knowledge_fts
                       (concept_id, record_id, title, content, aliases, category_name, domain_name, keywords)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (cid, rec_id, title, content, " ".join(aliases), cat_name, group_domain_name,
                 " ".join(keywords)),
            )

        # Concept-level FTS row (title = name, full text) — mirrors existing data
        cur.execute(
            """INSERT INTO knowledge_fts
                   (concept_id, record_id, title, content, aliases, category_name, domain_name, keywords)
               VALUES (?,?,?,?,?,?,?,?)""",
            (cid, None, e["name"], e["answer"] + " " + e["explanation"],
             " ".join(aliases), cat_name, group_domain_name, " ".join(keywords)),
        )

        for i, alias in enumerate(aliases):
            cur.execute(
                """INSERT OR IGNORE INTO aliases
                       (id, concept_id, alias, alias_normalized, alias_type)
                   VALUES (?,?,?,?,?)""",
                (f"al_{cid}_{i}", cid, alias, " ".join(alias.lower().split()), "synonym"),
            )

        # Two chunks so lesson reading works on FAQ concepts too.
        for idx, (ctype, text) in enumerate(
            (("definition", f"{e['name']}: {e['answer']}"), ("explanation", e["explanation"]))
        ):
            chunk_id = f"chk_{cid}_{idx}"
            cur.execute(
                """INSERT INTO chunks
                       (id, concept_id, chunk_index, chunk_type, text_content, token_estimate,
                        header_context, embedding_id, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (chunk_id, cid, idx, ctype, text, max(1, len(text.split())),
                 f"{group_domain_name} > {cat_name} > {e['name']}", None, now),
            )

    # External-content FTS over chunks must be rebuilt after inserts.
    cur.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('rebuild')")

    c.commit()

    total = cur.execute("SELECT COUNT(*) FROM concepts WHERE id LIKE 'c_faq_%'").fetchone()[0]
    fts = cur.execute("SELECT COUNT(*) FROM knowledge_fts WHERE concept_id LIKE 'c_faq_%'").fetchone()[0]
    print(f"\nFAQ concepts: {total}   FTS rows: {fts}")

    # ---------- verification ----------
    probes = [
        ("how to study effectively", "how to study"),
        ("why is the sky blue", "why is the sky blue"),
        ("money saving tips", "saving money"),
        ("phone battery draining", "battery"),
        ("is using ai cheating", "cheating"),
        ("tiers of government in nigeria", "tiers of government"),
    ]
    print("\nretrieval check:")
    ok = 0
    for label, q in probes:
        toks = [t for t in re.findall(r"[a-z]+", q.lower()) if len(t) > 1]
        match = " OR ".join(toks)
        rows = cur.execute(
            """SELECT title FROM knowledge_fts
               WHERE knowledge_fts MATCH ? ORDER BY rank LIMIT 3""",
            (match,),
        ).fetchall()
        top = rows[0][0] if rows else "NO MATCH"
        flag = "OK " if rows else "MISS"
        if rows:
            ok += 1
        print(f"  [{flag}] {label:32s} -> {top}")
    print(f"\n{ok}/{len(probes)} probes retrieved results")
    c.close()


if __name__ == "__main__":
    main()
