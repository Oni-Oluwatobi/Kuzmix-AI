"""Mirror of QueryNormalizer.stem/canonicalWord to sanity-check the
Kotlin unit-test expectations without needing a JVM build."""

CANON = {
    "maths": "mathematics", "math": "mathematics", "bio": "biology",
    "chem": "chemistry", "phys": "physics", "econs": "economics",
    "econ": "economics", "govt": "government", "geog": "geography",
    "agric": "agriculture",
    "colour": "color", "behaviour": "behavior", "centre": "center",
    "litre": "liter", "metre": "meter", "organise": "organize",
    "analyse": "analyze", "sulphur": "sulfur", "practise": "practice",
    "programme": "program",
}


def stem(word):
    if len(word) < 4 or not word.isalpha():
        return word
    w = word
    if w.endswith("ied") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith("ies") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith("sses"):
        w = w[:-2]
    elif w.endswith(("ches", "shes", "xes", "zes")):
        w = w[:-2]
    elif w.endswith("ses") and len(w) > 4:
        w = w[:-2]
    elif w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]

    verb = False
    if w.endswith("ing") and len(w) > 5:
        verb, w = True, w[:-3]
    elif w.endswith("ed") and len(w) > 4:
        verb, w = True, w[:-2]

    if verb and len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiou":
        w = w[:-1]
    if len(w) > 4 and w.endswith("e"):
        w = w[:-1]
    return w if len(w) >= 3 else word


def key(word):
    return stem(CANON.get(word, word))


pairs = [
    ("organism", "organisms"), ("cell", "cells"), ("class", "classes"),
    ("box", "boxes"), ("battery", "batteries"), ("process", "processes"),
    ("study", "studies"), ("study", "studied"), ("study", "studying"),
    ("produce", "produced"), ("produce", "producing"),
    ("run", "running"), ("stop", "stopped"),
    ("color", "colour"), ("behavior", "behaviour"), ("center", "centre"),
    ("liter", "litre"), ("meter", "metre"), ("organize", "organise"),
    ("analyze", "analyse"), ("sulfur", "sulphur"), ("practice", "practise"),
    ("program", "programme"), ("mathematics", "maths"),
    ("mathematics", "math"), ("biology", "bio"), ("chemistry", "chem"),
    ("physics", "phys"), ("economics", "econs"), ("government", "govt"),
]

bad = 0
for a, b in pairs:
    ka, kb = key(a), key(b)
    ok = ka == kb
    if not ok:
        bad += 1
    print(f"{'OK ' if ok else 'BAD'} {a:12s}->{ka:12s} {b:12s}->{kb}")

checks = [
    (key("2"), "2"),
    (key("f=ma"), "f=ma"),
]
for got, want in checks:
    ok = got == want
    if not ok:
        bad += 1
    print(f"{'OK ' if ok else 'BAD'} passthrough {got!r} == {want!r}")

print(f"\n{bad} mismatches")
