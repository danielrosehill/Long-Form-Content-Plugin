#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""or_book.py: the supervised route for researched non-fiction. Cheap OpenRouter models read, write and check; Claude
reads the result afterwards (skill `openrouter-offload`, plugin long-form-content). Standard library only.

The principle: the cheap model READS and CHECKS, the good model only WRITES, and nothing after the draft adds text.

  init      write an example book.json into the state folder
  sources   fetch Wikipedia titles and copy local files into <state>/sources/ (no API key needed)
  estimate  expected cost of the whole book against limit_usd (no API key needed)
  outline   plan model writes outline.json from the brief and the source keys (or write it by hand, or use from-manifest)
  from-manifest  build outline.json from a long-form-content workspace (longform.toml chapters + their briefs)
  dossier   read model reads every source of a chapter IN FULL, in chunks, and copies verbatim quotes; the script keeps
            only quotes really present in the source
  draft     write model drafts each chapter section by section from its dossier, tagging every paragraph with the fact
            numbers it used; then trim: read model flags unsupported sentences, judge model rules on only the flagged ones
            (cut, or a correction no longer than the original), read model appeals each cut against the full sources,
            sentences repeating an earlier chapter are deleted by word overlap. The script deletes; no model adds text.
  write     chapters as plain markdown into the workspace's manuscript folder
  run       outline (if none), dossier, draft, write; resumable at every step
  cost      measured spend from <state>/usage.jsonl
  bench     section 1 of one chapter by several models from the same dossier, with each one's flagged share and cost

  OPENROUTER_API_KEY=... uv run or_book.py <command> [--dir offload] [--to N] [--cap USD]

Paths in book.json resolve against the folder you run from (the workspace root). State lives in --dir (default
`offload/`): book.json, outline.json, sources/, dossier-NN.json, draft-NN.json, flags-NN.json, chNN.json, usage.jsonl.
Every call checks the spend so far against limit_usd (or --cap) first and stops the run when it is reached.
"""
import argparse, concurrent.futures, json, os, re, shutil, subprocess, sys, time, tomllib, unicodedata, urllib.error, urllib.parse, urllib.request
from pathlib import Path

UA = "long-form-content-offload/1.0 (generic client)"
STOP = set("the a an and or but of to in on at for from by with as that this it its was were is are be been had has have he she they his her their who which when where not no than then into over after before said says would could".split())
DEFAULT_MODELS = {"plan": "qwen/qwen4-max", "draft": "qwen/qwen4-max", "read": "openai/gpt-6-luna", "judge": "google/gemini-3.8-flash"}
EXAMPLE = {
    "title": "Working title",
    "brief": "What the book covers, what is contested, and the date or event where it stops.",
    "audience": "Who reads it, in one line.",
    "style": "How it should be a pleasure to read: the mystery, the machine, the people. Calm narrator, plain explanations, a dry line now and then.",
    "chapters": 8, "sections": 4, "section_words": 600,
    "sources": [
        {"key": "Example article", "wiki": "Example article"},
        {"key": "investigation", "file": "research/sources/investigation.txt"},
        {"key": "podcast-1", "file": "research/sources/podcast-1.txt", "role": "angle"}],
    "models": DEFAULT_MODELS,
    "limit_usd": 1.0,
    "output": "manuscript"}

HOUSE = """You write popular non-fiction that is a pleasure to read: a real book with a thread, not an encyclopaedia entry.
Prose only, paragraphs of 3 to 6 sentences separated by a blank line. No headings, lists, markdown or footnotes.
Tell it through particular people doing particular things with named objects. Explain how things work in plain words with everyday comparisons.
Avoid: lists of dates ("On 3 March ... On 4 March ..."), "not X but Y", "a testament to", "tapestry", "little did", "in that moment", "would come to",
rhetorical questions, neat aphorisms closing paragraphs, summaries of what was just shown, a moral at the end, first person.
Never mention this book, another book, chapters, sources, articles or podcasts: just tell it, attributing claims to people, governments and newspapers.

This is non-fiction. Facts (names, dates, numbers, places, events, quotations, claims) come ONLY from the FACTS given. Write in your own words.
No invented scenes, dialogue, thoughts or weather. On contested matters say what each side holds, attributed, and get on with the story."""


# ---- state ---------------------------------------------------------------------------------------------------------------------
class Book:
    def __init__(self, d, cap=None):
        self.dir = Path(d)
        self.spec = json.loads((self.dir / "book.json").read_text())
        self.models = {**DEFAULT_MODELS, **self.spec.get("models", {})}
        self.limit = cap if cap is not None else self.spec.get("limit_usd", 1.0)
        self.usage = self.dir / "usage.jsonl"
        self.src = {s["key"]: s for s in self.spec.get("sources", [])}

    def load(self, n): return json.loads((self.dir / n).read_text())
    def save(self, n, d): (self.dir / n).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")

    def chapter(self, n):
        f = self.dir / f"ch{n:02d}.json"
        return json.loads(f.read_text()) if f.exists() else None

    def spent(self, prefix=""):
        if not self.usage.exists(): return 0.0
        return sum((r.get("cost") or 0) for r in map(json.loads, self.usage.read_text().splitlines()) if r["stage"].startswith(prefix))

    def angle(self, k): return self.src.get(k, {}).get("role") == "angle"

    def system(self):
        s = self.spec
        return "\n\n".join(filter(None, [HOUSE, f"THE BOOK: {s['title']}. {s.get('brief', '')}", f"READER: {s['audience']}" if s.get("audience") else "", "STYLE: " + s.get("style", "")]))

    def call(self, role, system, user, stage, max_tokens=9000, temperature=0.8, want_json=False, model=None, tries=4):
        u = self.spent()
        if u >= self.limit: sys.exit(f"spend cap reached: ${u:.3f} of ${self.limit} (limit_usd in book.json, or --cap). Nothing more was sent.")
        return call(model or self.models[role], system, user, stage, self.usage, max_tokens, temperature, want_json, tries)


def call(model, system, user, stage, usage, max_tokens=9000, temperature=0.8, want_json=False, tries=4):
    key = os.environ.get("OPENROUTER_API_KEY") or sys.exit("OPENROUTER_API_KEY is not set")
    body = {"model": model, "temperature": temperature, "max_tokens": max_tokens, "usage": {"include": True}, "reasoning": {"enabled": False},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    if want_json: body["response_format"] = {"type": "json_object"}
    last = None
    for i in range(tries):
        req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", json.dumps(body).encode(),
                                     {"authorization": "Bearer " + key, "content-type": "application/json", "x-title": "long-form-content"})
        try:
            d = json.load(urllib.request.urlopen(req, timeout=400))
            if "choices" not in d: raise ValueError(str(d)[:300])
            c, u = d["choices"][0], d.get("usage") or {}
            with Path(usage).open("a") as f:
                f.write(json.dumps({"stage": stage, "model": model, "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
                                    "cost": u.get("cost"), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n")
            txt = (c["message"]["content"] or "").strip()
            if c.get("finish_reason") == "length" or not txt: raise ValueError(f"finish {c.get('finish_reason')}, {len(txt)} chars")
            if want_json: txt = json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]  # some replies add text after the object
            return txt, u
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code} {e.read()[:300].decode(errors='replace')}"
            if e.code == 400 and "easoning" in last and body["reasoning"].get("enabled") is False:  # models that cannot turn reasoning off
                body["reasoning"] = {"effort": "low"}; body["max_tokens"] += 4000; continue
            if 400 <= e.code < 500 and e.code not in (408, 429): break
        except Exception as e:  # noqa: BLE001  timeouts, truncated or malformed replies: retry
            last = repr(e)
        time.sleep(4 * (i + 1))
    raise RuntimeError(f"{stage} {model}: {last}")


# ---- text ----------------------------------------------------------------------------------------------------------------------
ABBR = re.compile(r"\b(?:Mr|Mrs|Ms|Dr|St|No|Prof|Gen|Col|Lt|Capt|Rev|vs|Jr|Sr|Inc|Ltd|Co|Mt|Ft|Adm|Sgt|[A-Z])\.$")
SLOP = re.compile(r"\bnot (?:just|only|merely|simply)\b|testament to|\btapestry|something shifted|little did|in that moment|would come to", re.I)


def squash(t): return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", t).lower()).strip()
def clean(t): return re.sub(r"\s+", " ", t.translate(str.maketrans({"*": "", "_": " "}))).strip()


def sentences(p):
    out = []
    for bit in re.split(r'(?<=[.!?])\s+|(?<=[.!?]["”])\s+(?=[A-Z"“0-9])', p):
        if out and (ABBR.search(out[-1]) or (out[-1].count('"') % 2 == 1)): out[-1] += " " + bit
        elif bit: out.append(bit)
    return out


def content(x): return {w for w in squash(x).split() if w not in STOP and len(w) > 2}


def repeats(ss, earlier):
    """Sentences most of whose content words already stood in one earlier sentence."""
    bad, seen = set(), [content(x) for x in earlier]
    for i, x in enumerate(ss):
        w = content(x)
        if len(w) >= 5 and any(len(w & y) / len(w) >= .72 for y in seen): bad.add(i)
        seen.append(w)
    return bad


def slugify(t): return re.sub(r"[^a-z0-9]+", "-", squash(t)).strip("-")[:48] or "chapter"


# ---- sources -------------------------------------------------------------------------------------------------------------------
def fetch_wiki(title):
    q = urllib.parse.urlencode({"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "format": "json", "titles": title})
    url = "https://en.wikipedia.org/w/api.php?" + q
    if shutil.which("curl"):  # Wikipedia has throttled urllib while curl with the same user agent got through
        r = subprocess.run(["curl", "-sS", "--fail", "-A", UA, url], capture_output=True, text=True, timeout=90)
        if r.returncode == 0: return next(iter(json.loads(r.stdout)["query"]["pages"].values())).get("extract", "")
    d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": UA}), timeout=60))
    return next(iter(d["query"]["pages"].values())).get("extract", "")


def cache_path(b, k): return b.dir / "sources" / (slugify(k) + ".txt")


def sources(b):
    (b.dir / "sources").mkdir(parents=True, exist_ok=True)
    rows, fetched = [], False
    for k, s in b.src.items():
        f = cache_path(b, k)
        if not f.exists():
            if "wiki" in s:
                if fetched: time.sleep(6)  # one request every 6 s; retry throttled titles later
                fetched = True
                try: t = fetch_wiki(s["wiki"])
                except Exception as e: rows.append({"key": k, "error": repr(e)[:120]}); continue  # noqa: BLE001
                t = re.split(r"\n== (?:See also|References|Notes|Bibliography|Further reading|External links) ==", t)[0]
                if not t: rows.append({"key": k, "error": "empty: wrong title? titles are exact, en dashes included"}); continue
                f.write_text(t)
            elif "file" in s: shutil.copyfile(s["file"], f)
            else: rows.append({"key": k, "error": "needs wiki or file"}); continue
        rows.append({"key": k, "role": s.get("role", "fact"), "chars": len(f.read_text())})
    for r in rows: print(json.dumps(r))


def raw(b, k):
    f = cache_path(b, k)
    if not f.exists(): sys.exit(f"source {k!r} is not cached: run `sources` first")
    return f.read_text()


# ---- outline -------------------------------------------------------------------------------------------------------------------
def brief(c):
    return f"CHAPTER {c['n']}: {c['title']}\nQuestion: {c['question']}\nOpens: {c['opens']}\nSections: {' / '.join(c['sections'])}\nEnds: {c['ends']}" + \
        (f"\nCHAPTER BRIEF\n{c['brief_text']}" if c.get("brief_text") else "")


def match_keys(b, keys):
    norm = lambda k: squash(re.sub(r"^(?:wikipedia|podcast|report|article) ", "", k, flags=re.I))
    known = {norm(k): k for k in b.src}
    lost = [k for k in keys if norm(k) not in known]
    return list(dict.fromkeys(known[norm(k)] for k in keys if norm(k) in known)), lost


def outline(b):
    s = b.spec
    leads = "\n".join(f"- {k}{' (angle only: AI-written or opinion, never facts)' if b.angle(k) else ''}: {raw(b, k)[:1200].replace(chr(10), ' ')}" for k in b.src)
    user = f"""Plan this non-fiction book before a word is written: {s['chapters']} chapters of {s['sections']} sections, one line of argument from first page to last.
Every chapter is ONE question a curious reader would ask, opened on a concrete person, object, moment or puzzle (not background), worked out step by step, answered or honestly
left open at the end, and handing on to the next. Background takes one chapter at most. No chapter is a list of events. No two chapters cover the same ground.
Reply with JSON: {{"through_line": "...", "chapters": [{{"n": 1, "title": "...", "question": "...", "opens": "...", "sections": ["one line each, under 30 words, exactly {s['sections']}"],
"ends": "...", "not_here": "what belongs to a neighbouring chapter", "sources": ["3 to 6 keys from SOURCE KEYS, spelled exactly"]}}]}}

SOURCE KEYS, each with the start of its text
{leads}"""
    for _ in range(2):
        d, _ = b.call("plan", b.system(), user, "outline", 14000, 0.7, True)
        if "chapters" in d: break
    for c in d["chapters"]:
        c["sources"], c["lost"] = match_keys(b, c.get("sources", []))
    b.save("outline.json", d)
    print(json.dumps({"chapters": len(d["chapters"]), "lost": {c["n"]: c["lost"] for c in d["chapters"] if c["lost"]}, "usd": round(b.spent(), 4)}))


def from_manifest(b):
    """A long-form-content workspace: chapters from longform.toml, each chapter's brief as its brief, sources = book.json keys named in the brief."""
    m = tomllib.loads(Path("longform.toml").read_text())
    n_sec, out = b.spec["sections"], []
    for i, ch in enumerate(m.get("chapter", []), 1):
        bt = Path(ch["brief"]).read_text() if Path(ch.get("brief", "")).exists() else ""
        keys = [k for k in b.src if k.lower() in bt.lower()]
        if not keys: sys.exit(f"{ch['id']}: its brief names none of book.json's source keys; list them under the brief's Sources section")
        arg = re.search(r"## Argument\s+(.+?)(?=\n## |\Z)", bt, re.S)
        out.append({"n": i, "id": ch["id"], "stem": f"{ch['id']}-{ch['slug']}", "title": ch["title"], "question": (arg[1].strip()[:400] if arg else ch["title"]),
                    "opens": "as the brief's Seams section says", "ends": "as the brief's Seams section says",
                    "sections": [f"part {k} of {n_sec} of the brief's Must cover, in order" for k in range(1, n_sec + 1)], "sources": keys, "brief_text": bt})
    b.save("outline.json", {"through_line": m.get("project", {}).get("promise", ""), "chapters": out})
    print(json.dumps({"chapters": len(out), "sources": {c["id"]: c["sources"] for c in out}}))


# ---- dossier -------------------------------------------------------------------------------------------------------------------
def dossier(b, c):
    f = b.dir / f"dossier-{c['n']:02d}.json"
    if f.exists(): return json.loads(f.read_text())
    jobs = []
    for k in c["sources"]:
        t = raw(b, k)
        if b.angle(k): t = t[:40000]
        jobs += [(k, t[i:i + 24000]) for i in range(0, min(len(t), 96000), 23000)]

    def one(j):
        k, t = j
        user = f"""{brief(c)}

From the SOURCE below copy out everything this chapter could use: what happened, numbers, how a thing works, who thought of it, quotations, odd concrete details, disagreements. Best material first, at most 22 items, none if nothing fits.
Each item is a verbatim run of 8 to 60 words from the source, plus a 3 to 10 word note saying what it is about (who, what, when, if the quote alone does not say). Verbatim: a script rejects anything else.
JSON: {{"items": [{{"quote": "...", "note": "..."}}]}}

SOURCE {k}
{t}"""
        try: d, _ = b.call("read", "You are a book researcher. You copy exactly.", user, "dossier", 9000, 0.1, True)
        except RuntimeError as e: print(f"dossier {k}: {e}"[:200], file=sys.stderr); return []
        hay = squash(t)
        return [dict(x, source=k) for x in d.get("items", []) if len(squash(x.get("quote") or "").split()) >= 6 and squash(x["quote"]) in hay]

    with concurrent.futures.ThreadPoolExecutor(6) as ex: per = list(ex.map(one, jobs))
    items, seen = [], set()
    for x in (y for r in range(max(map(len, per), default=0)) for p in per if r < len(p) for y in [p[r]]):  # best of every chunk first
        w = squash(x["quote"])
        if w[:60] not in seen: seen.add(w[:60]); items.append(x)
    d = [dict(x, id=i, angle=b.angle(x["source"])) for i, x in enumerate(items[:150], 1)]
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({"ch": c["n"], "facts": len(d), "hard": sum(not x["angle"] for x in d), "usd": round(b.spent(), 4)}), flush=True)
    return d


def facts(d, angles=True):
    return "\n".join(f"F{x['id']}{' (angle: explanation only, never a fact)' if x['angle'] else ''} [{x['source']}; {x.get('note', '')}] {x['quote']}" for x in d if angles or not x["angle"])


# ---- draft and trim ------------------------------------------------------------------------------------------------------------
def section(b, c, d, sc, i, told, model=None):
    secs = c["sections"]
    user = f"""THE BOOK SO FAR (never tell any of it again as new; a word of reminder is enough)
{told or "This is the first chapter."}

{brief(c)}

FACTS FOR THIS CHAPTER
{facts(d, False)}

ANGLES (a question or a way to explain worth trying; never state anything here as fact, and leave out any detail the FACTS lack)
{chr(10).join("- " + x.get("note", "") for x in d if x["angle"]) or "None."}

THE CHAPTER SO FAR
{(chr(10) * 2).join(sc) or "Nothing yet: you are writing its opening."}

WRITE SECTION {i + 1} OF {len(secs)}: {secs[i]}
About {b.spec.get('section_words', 600)} words, going straight on from the chapter so far. Facts (names, dates, numbers, events, quotations, claims) come only from the numbered FACTS, not used yet above; plain everyday explanation and comparison is yours
to write, so a reader who knows nothing understands and enjoys it. Each fact once. Choose the facts that make the story; leave the rest. Do not summarise, do not announce what is coming, and never mention this book, another book, chapters or sources.
End every paragraph with the numbers of the facts it rests on, like [F3 F18]; a paragraph of pure explanation ends with [X]. Only the paragraphs."""
    txt, _ = b.call("draft", b.system(), user, "draft" if not model else "bench", 5000, 0.8, model=model)
    out = []
    for p in re.split(r"\n\s*\n", txt):
        ids = [int(x) for x in re.findall(r"F(\d+)", " ".join(re.findall(r"\[[^\]]*\]", p)))]
        p = clean(re.sub(r"\s*\[[^\]]*\]", "", p))
        if p and not p.startswith("#"): out.append((p, ids))
    return out


def unsupported(b, d, paras, stage):
    user = f"""FACTS
{facts(d, False)}

Below are numbered sentences from a book. List only sentences with a SPECIFIC claim that is wrong against the FACTS or appears nowhere in them: a person, date, number, place, event, quotation, a named thing's
particular deed or ability, who said what. Never list: definitions and textbook explanation of how a kind of thing works, comparisons, jokes, opinion-free rephrasing, rounding (about, nearly), common geography, links between sentences, an inference the FACTS plainly allow.
kind: "contradicted" (the FACTS say otherwise) or "invented" (a specific claim found nowhere). JSON: {{"unsupported": [{{"n": 4, "kind": "...", "problem": "..."}}]}}

""" + "\n".join(f"{i}. {x}" for i, x in enumerate(paras, 1))
    d2, _ = b.call("read", "You are a strict fact checker. You trust only the FACTS, never memory.", user, stage, 8000, 0.0, True)
    return {u["n"] - 1: u.get("problem") for u in d2.get("unsupported", []) if isinstance(u.get("n"), int) and 0 < u["n"] <= len(paras)}


def judge(b, d, flat, flagged, told):
    """The flagging reader is literal to a fault; a better model rules on only the flagged sentences. It sees every dossier of the book,
    because with only its own it cut true lines that another chapter's sources carry."""
    if not flagged: return {}
    seen = {squash(x["quote"]) for x in d}
    more = [x for f in sorted(b.dir.glob("dossier-*.json")) for x in json.loads(f.read_text()) if not x["angle"] and squash(x["quote"]) not in seen and not seen.add(squash(x["quote"]))]
    user = f"""FACTS
{facts(d)}

MORE FACTS FROM THE BOOK'S OTHER SOURCES (as good as the above)
{chr(10).join(f"G{i} [{x['source']}] {x['quote']}" for i, x in enumerate(more, 1))}

TOLD IN EARLIER CHAPTERS (also true)
{told}

A literal-minded checker flagged the sentences marked >> in the chapter below. Rule on each.
"keep": the facts support it in other words; or it is ordinary explanation, common knowledge, a comparison, a narrator's link or a fair inference. "cut": it states a specific thing (name, date, number, place, order of events, who did or said or thought what) that the facts contradict, or that is nowhere in them and is not common knowledge; or a false general claim about how something works.
Give only the cuts. If a few words make it right, give "fix": the whole sentence corrected from the facts, no longer than before; else "fix": "".
JSON: {{"cut": [{{"n": 12, "problem": "...", "fix": "..."}}]}}

""" + "\n".join(f"{'>> ' if i in flagged else ''}{i + 1}. {x}" for i, x in enumerate(flat))
    r, _ = b.call("judge", "You are a fair, exact editor of popular non-fiction. You trust the FACTS and know the subject.", user, "judge", 8000, 0.0, True)
    return {x["n"] - 1: x for x in r.get("cut", []) if isinstance(x.get("n"), int) and x["n"] - 1 in flagged}


def appeal(b, c, flat, un):
    """Before a cut stands, the read model looks for the sentence in the sources IN FULL (the dossier is only a sample) and the script checks the quote."""
    if not un: return {}
    keys = [k for k in c["sources"] if not b.angle(k)] + [k for k in b.src if k not in c["sources"] and not b.angle(k)]
    src, n = [], 0
    for k in keys:
        t = raw(b, k)[: 200000 if k in c["sources"] else 40000]
        if n + len(t) > 700000: break
        src.append(f"## {k}\n{t}"); n += len(t)
    hay = squash("\n".join(src))
    user = "For each numbered sentence, copy from the SOURCES the words that state the same fact: verbatim, 6 to 40 words. If no source says it, quote \"\".\nJSON: {\"support\": [{\"n\": 3, \"quote\": \"...\"}]}\n\nSENTENCES\n" + \
        "\n".join(f"{j + 1}. {flat[j]}" for j in sorted(un)) + "\n\nSOURCES\n" + "\n\n".join(src)
    d, _ = b.call("read", "You find quotations exactly.", user, "appeal", 6000, 0.0, True)
    return {x["n"] - 1: x["quote"] for x in d.get("support", []) if isinstance(x.get("n"), int) and x["n"] - 1 in un and len(squash(x.get("quote") or "").split()) >= 5 and squash(x["quote"]) in hay}


def chapter(b, c):
    d = dossier(b, c)
    prev = [b.chapter(i) for i in range(1, c["n"])]
    if not all(prev): sys.exit(f"chapter {c['n']}: an earlier one is missing (chapters of one book run in order)")
    told = "\n".join(f"Chapter {p['n']}, {p['title']}: " + " ".join(p["ledger"]) for p in prev) + ("\nLast paragraph: " + prev[-1]["paragraphs"][-1] if prev else "")
    df, paras = b.dir / f"draft-{c['n']:02d}.json", []
    if df.exists(): paras = [tuple(x) for x in json.loads(df.read_text())]  # raw sections are kept so a later failure never pays for them twice
    for i in range(0 if paras else len(c["sections"])):
        paras += [(p, ids, i) for p, ids in section(b, c, d, [x[0] for x in paras], i, told)]
    df.write_text(json.dumps(paras, ensure_ascii=False, indent=1) + "\n")
    earlier = [x for p in prev for y in p["paragraphs"] for x in sentences(y)]
    ss = [(k, x) for k, (p, *_) in enumerate(paras) for x in sentences(p)]
    flat = [x for _, x in ss]
    fl = b.dir / f"flags-{c['n']:02d}.json"
    flagged = json.loads(fl.read_text()) if fl.exists() else {str(k): v for k, v in unsupported(b, d, flat, "flag").items()}
    fl.write_text(json.dumps(flagged, indent=1))
    un = judge(b, d, flat, {int(k) for k in flagged}, told)
    kept = appeal(b, c, flat, {j for j, x in un.items() if not x.get("fix")})
    for j in kept: del un[j]
    fixed = {}
    for j, x in list(un.items()):
        if x.get("fix") and len(x["fix"].split()) <= len(flat[j].split()) + 8: fixed[j] = (flat[j], clean(x["fix"])); flat[j] = fixed[j][1]; del un[j]
    un = {j: x.get("problem") for j, x in un.items()}
    rep = repeats(flat, earlier)
    cut = set(un) | rep
    out, after = [], []
    for k in range(len(paras)):
        keep = [(j, flat[j]) for j, (kk, _) in enumerate(ss) if kk == k]
        for j, _ in keep:
            if j in cut:
                nxt = next((flat[m] for m in range(j + 1, len(flat)) if m not in cut), "")
                after.append({"cut": flat[j], "why": un.get(j) or "repeats an earlier chapter", "next": nxt})
        t = " ".join(x for j, x in keep if j not in cut)
        if t: out.append((t, paras[k][2] if len(paras[k]) > 2 else 0))
    led, _ = b.call("read", "You keep a book's continuity notes.", 'In 8 to 12 short lines, what this chapter told (people, events, explanations given, comparisons used, what was left open), so a later chapter does not repeat it. JSON: {"ledger": ["..."]}\n\n' +
                    "\n\n".join(t for t, _ in out), "ledger", 3000, 0.1, True)
    b.save(f"ch{c['n']:02d}.json", {"n": c["n"], "title": c["title"], "stem": c.get("stem"), "model": b.models["draft"], "paragraphs": [t for t, _ in out], "section_of": [s for _, s in out],
                                    "ledger": led["ledger"], "cut": after, "fixed": [{"before": x, "after": y} for x, y in fixed.values()], "flagged": len(flagged),
                                    "kept_on_appeal": [{"sentence": flat[j], "quote": q} for j, q in kept.items()], "used": sorted({i for _, l, *_ in paras for i in l})})
    print(json.dumps({"ch": c["n"], "paragraphs": len(out), "words": sum(len(t.split()) for t, _ in out), "sentences": len(flat), "flagged": len(flagged), "cut": len(un),
                      "appeal": len(kept), "fixed": len(fixed), "repeats": len(rep), "usd": round(b.spent(), 4)}), flush=True)


def write(b):
    o = b.load("outline.json")
    out = Path(b.spec.get("output", "manuscript")); out.mkdir(parents=True, exist_ok=True)
    done = []
    for c in o["chapters"]:
        ch = b.chapter(c["n"])
        if not ch: break
        stem = ch.get("stem") or f"ch{c['n']:02d}-{slugify(c['title'])}"
        f = out / f"{stem}.md"
        body, last = [], None
        for t, s in zip(ch["paragraphs"], ch["section_of"]):
            if last is not None and s != last and b.spec.get("section_breaks"): body.append("* * *")
            body.append(t); last = s
        f.write_text(f"# {ch['title']}\n\n" + "\n\n".join(body) + "\n"); done.append(str(f))
    print(json.dumps({"written": done, "of": len(o["chapters"])}))


# ---- cost ----------------------------------------------------------------------------------------------------------------------
def estimate(b):
    s = b.spec
    words = s["sections"] * s.get("section_words", 600)
    per = s.get("est_usd_per_chapter") or round(0.07 * words / 2400, 3)  # measured: about $0.05 to $0.10 a 2,000 to 2,400-word chapter with the default models (references/models.md)
    est = round(0.02 + s["chapters"] * per, 2)
    print(json.dumps({"chapters": s["chapters"], "words_per_chapter": words, "usd_per_chapter": per, "estimate_usd": est, "limit_usd": b.limit, "spent_usd": round(b.spent(), 4),
                      "models": b.models, "note": "stop and ask before the run passes the estimate by 25%; set limit_usd at that line"}))


def cost(b):
    by = {}
    if b.usage.exists():
        for r in map(json.loads, b.usage.read_text().splitlines()):
            k = (r["stage"], r["model"]); by[k] = by.get(k, 0) + (r.get("cost") or 0)
    print(json.dumps({"usd": round(b.spent(), 4), "by_stage": {f"{s} {m}": round(v, 4) for (s, m), v in sorted(by.items())}}, indent=1))


def bench(b, n, out, models):
    c = next(x for x in b.load("outline.json")["chapters"] if x["n"] == n); d = dossier(b, c)
    told = "\n".join(" ".join(b.chapter(i)["ledger"]) for i in range(1, n) if b.chapter(i))
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    mark = b.usage.stat().st_size if b.usage.exists() else 0

    def one(m):
        t0 = time.time()
        try: ps = section(b, c, d, [], 0, told, m)
        except RuntimeError as e: return {"model": m, "error": str(e)[-140:]}
        ss = [x for p, _ in ps for x in sentences(p)]
        un = unsupported(b, d, ss, "bench-judge")
        (out / (m.replace("/", "__") + ".txt")).write_text("\n\n".join(p for p, _ in ps) + "\n\nUNSUPPORTED\n" + "\n".join(f"- {ss[i]} ({w})" for i, w in un.items()))
        return {"model": m, "words": sum(len(x.split()) for x in ss), "sentences": len(ss), "unsupported": len(un), "slop": len(SLOP.findall(" ".join(ss))),
                "avg_sentence": round(sum(len(x.split()) for x in ss) / max(1, len(ss)), 1), "s": round(time.time() - t0)}
    with concurrent.futures.ThreadPoolExecutor(8) as ex: res = list(ex.map(one, models))
    cost_by = {}
    with b.usage.open() as f:
        f.seek(mark)
        for r in map(json.loads, f.read().splitlines()):
            if r["stage"] == "bench": cost_by[r["model"]] = r.get("cost")
    for r in res: r["usd"] = cost_by.get(r["model"]); print(json.dumps(r))
    (out / "results.json").write_text(json.dumps(res, indent=1) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices="init sources estimate outline from-manifest dossier draft write run cost bench".split())
    ap.add_argument("rest", nargs="*"); ap.add_argument("--dir", default="offload"); ap.add_argument("--to", type=int, default=999); ap.add_argument("--cap", type=float)
    a = ap.parse_args()
    if a.cmd == "init":
        p = Path(a.dir); p.mkdir(parents=True, exist_ok=True)
        if (p / "book.json").exists(): sys.exit(f"{p}/book.json exists")
        return (p / "book.json").write_text(json.dumps(EXAMPLE, indent=1) + "\n") or print(f"wrote {p}/book.json")
    b = Book(a.dir, a.cap)
    if a.cmd == "sources": return sources(b)
    if a.cmd == "estimate": return estimate(b)
    if a.cmd == "cost": return cost(b)
    if a.cmd == "outline": return outline(b)
    if a.cmd == "from-manifest": return from_manifest(b)
    if a.cmd == "write": return write(b)
    if a.cmd == "bench": return bench(b, int(a.rest[0]), a.rest[1], a.rest[2:])
    if a.cmd == "run" and not (b.dir / "outline.json").exists(): outline(b)
    for c in b.load("outline.json")["chapters"]:
        if c["n"] > a.to: break
        if a.cmd == "dossier": dossier(b, c)
        elif not b.chapter(c["n"]): chapter(b, c)
    if a.cmd == "run": write(b)


if __name__ == "__main__": main()
