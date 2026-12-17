from pathlib import Path

p = Path("tools/add_faq_corpus.py")
s = p.read_text(encoding="utf-8")
s = s.replace('(cid, topic_id, cat_id, DOMAIN_ID, e["name"]', '(cid, topic_id, cat_id, group_domain, e["name"]')
s = s.replace("cat_name, domain_name,", "cat_name, group_domain_name,")
s = s.replace('f"{domain_name} > {cat_name} > {e[\'name\']}"',
              'f"{group_domain_name} > {cat_name} > {e[\'name\']}"')
p.write_text(s, encoding="utf-8")
print("patched group domains")
