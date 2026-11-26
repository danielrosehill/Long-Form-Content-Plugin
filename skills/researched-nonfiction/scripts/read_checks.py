#!/usr/bin/env python3
"""Final-read checks for researched non-fiction (skill researched-nonfiction, plugin long-form-content). Standard library only.

Flags what fact verification misses: writer meta lines ("the sources say", "the next chapter"), first-person notes, stock phrases,
runs of dated paragraphs, capitalised words used once in the whole book (hard one-off names), and each chapter's last paragraph
(read it for a moral). With --logs, prints every verifier cut with the sentence that now follows it, to check for orphans.

  python3 read_checks.py [manuscript/] [--logs review/reports] [--json]

Exit 1 on an unambiguous meta line (this book, the next chapter, Wikipedia, a podcast) or a first-person note: those never ship.
"meta?" rows ("the sources", "one account") are often writer meta but also normal journalism ("defence sources said"): read them.
"""
import argparse, json, re, sys
from collections import Counter
from pathlib import Path

META = re.compile(r"\bwikipedia\b|\bthis book\b|\banother book\b|\b(?:next|previous|last|earlier|later|following) chapter\b|\bchapter (?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b"
                  r"|\bas we (?:saw|have seen|will see|shall see)\b|\bone correction\b|\bbefore I go on\b|\bpodcast\b|\bthe article\b|\baccording to (?:the|one|an) (?:article|entry)\b", re.I)
MAYBE = re.compile(r"\b(?:the|one|another|other|these|our|both) sources?\b|\baccording to (?:the|one) (?:source|report)\b|\bone account\b", re.I)  # journalism uses these too: judge by reading
FIRST = re.compile(r"(?<![\"'])\b(?:I|I've|I'm|I'll|I'd|let's)\b")
SLOP = re.compile(r"\bnot (?:just|only|merely|simply)\b|testament to|\btapestry|little did|in that moment|would come to|something shifted|it is worth noting|in the end, ", re.I)
DATED = re.compile(r"^(?:On|By|In|At) (?:\d{1,2} )?(?:January|February|March|April|May|June|July|August|September|October|November|December|\d{4})\b")
CAP = re.compile(r"\b[A-Z][a-z]+(?:[-'][A-Za-z]+)*\b")


def paras(text):
    out = []
    if m := re.search(r"^1\. ", text, re.M): text = text[m.start():]  # numbered-page formats: the header block above page 1 is not prose
    for p in re.split(r"\n\s*\n", text):
        p = re.sub(r"^\d+\.\s+", "", p.strip())  # numbered-page formats
        if p and not p.startswith("#") and not re.match(r"^[A-Z][a-z]+: ", p): out.append(re.sub(r"\s+", " ", p))
    return out


def outside_quotes(p): return re.sub(r'"[^"]*"|“[^”]*”', " ", p)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("path", nargs="?", default="manuscript"); ap.add_argument("--logs"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    p = Path(a.path)
    files = sorted(p.glob("*.md")) if p.is_dir() else [p]
    book, rows, hard = {f.name: paras(f.read_text()) for f in files}, [], False
    for name, ps in book.items():
        run = 0
        for i, x in enumerate(ps, 1):
            bare = outside_quotes(x)
            for m in META.finditer(bare): rows.append({"file": name, "para": i, "kind": "meta", "match": m[0], "text": x[:160]}); hard = True
            for m in MAYBE.finditer(bare): rows.append({"file": name, "para": i, "kind": "meta?", "match": m[0], "text": x[:160]})
            for m in FIRST.finditer(bare): rows.append({"file": name, "para": i, "kind": "first-person", "match": m[0], "text": x[:160]}); hard = True
            for m in SLOP.finditer(x): rows.append({"file": name, "para": i, "kind": "stock", "match": m[0]})
            run = run + 1 if DATED.match(x) else 0
            if run == 3: rows.append({"file": name, "para": i, "kind": "dated-run", "text": "three or more paragraphs in a row open on a date"})
        if ps: rows.append({"file": name, "kind": "last-paragraph", "text": ps[-1]})
    all_text = " ".join(" ".join(ps) for ps in book.values())
    lower = set(re.findall(r"\b[a-z][a-z'-]+\b", all_text))
    counts = Counter(CAP.findall(all_text))
    common = set()
    for d in ("/usr/share/dict/words", "/usr/share/dict/british-english"):  # a sentence-initial ordinary word is not a name
        if Path(d).exists(): common |= {w.strip() for w in open(d, errors="ignore") if w[:1].islower()}
    once = sorted(w for w, n in counts.items() if n == 1 and w.lower() not in lower and w.lower() not in common and len(w) > 3)
    rows.append({"kind": "single-use-capitalised", "count": len(once), "words": once})
    if a.logs:
        for f in sorted(Path(a.logs).glob("*facts*.json")):
            d = json.loads(f.read_text())
            for c in d.get("cut", []): rows.append({"file": f.name, "kind": "cut", "sentence": c.get("sentence"), "next": c.get("after") or c.get("next"), "why": c.get("why")})
    if a.json: print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            if r["kind"] == "single-use-capitalised": print(f"\nsingle-use capitalised words ({r['count']}): " + ", ".join(r["words"]))
            elif r["kind"] == "last-paragraph": print(f"\n[{r['file']}] last paragraph: {r['text']}")
            elif r["kind"] == "cut": print(f"\n[{r['file']}] cut: {r['sentence']}\n   next: {r['next']}")
            else: print(f"[{r.get('file')}] para {r.get('para')} {r['kind']}: {r.get('match', '')} | {r.get('text', '')}")
    sys.exit(1 if hard else 0)


if __name__ == "__main__": main()
