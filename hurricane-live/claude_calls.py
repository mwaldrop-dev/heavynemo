"""The two Claude calls, made with the Claude Code command line on this laptop, and the script that checks the brief's numbers.
No saved answers: when the command line isn't signed in or a call fails, that is what the caller gets back."""
import os, re, json, subprocess, time, shutil, collections
from PIL import Image, ImageDraw

EXE = os.environ.get("HL_CLAUDE", ""); MODEL = os.environ.get("HL_CLAUDE_MODEL", "sonnet"); STANDIN = os.environ.get("HL_STANDIN") == "1"
COMMON = ["-p", "--output-format", "json", "--safe-mode", "--restricted", "--strict-mcp-config", "--no-session-persistence", "--permission-prompts", "none", "--model", MODEL]
MONTHS = "January February March April May June July August September October November December".split()
said = lambda d: f"{MONTHS[int(d[5:7]) - 1]} {int(d[8:])}, {d[:4]}"

def signed_in():
    """(True or False, sentence for the page). Uses the command line's own status command."""
    if not EXE or not os.path.exists(EXE): return False, "The Claude command line was not found on this laptop."
    try: r = subprocess.run([EXE, "auth", "status"], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL, cwd="/mnt/c"); ok = json.loads(r.stdout).get("loggedIn") is True
    except Exception as e: return False, f"The Claude command line did not answer its status check ({type(e).__name__})."
    return ok, "The Claude command line is signed in." if ok else "The Claude command line on this laptop is not signed in."

def call(prompt, schema, system, tools, cwd, limit=150):
    r = subprocess.run([EXE, *COMMON, "--system-prompt", system, "--json-schema", json.dumps(schema), "--tools", tools], input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=limit, cwd=cwd)
    try: d = json.loads(r.stdout)
    except ValueError: raise RuntimeError(f"no readable answer (exit {r.returncode}): {(r.stderr or r.stdout).strip()[:200]}")
    if d.get("is_error") or not isinstance(d.get("structured_output"), dict): raise RuntimeError(str(d.get("result") or d.get("subtype") or "no structured answer")[:200])
    return d["structured_output"]

LOOK = dict(type="object", additionalProperties=False, required=["call", "sentence"], properties=dict(call=dict(type="string", enum=["gone", "standing", "unclear"]), sentence=dict(type="string", maxLength=220)))
LOOK_SYSTEM = """You compare two aerial photos of the same 40 meter square and say what became of one building. The yellow line is the building's outline from a public map; it can be a few meters off.
Answer gone if a building stood there in august.jpg and no longer stands there in after.jpg: bare ground, a bare slab, wreckage, or the building moved off its spot.
Answer standing if a building still stands there, even if its roof is damaged.
Answer unclear if you can't tell, if trees, shade or glare hide it, if it is a vehicle, dock or tent, or if no building stood there in august.jpg either.
Give one plain sentence, at most 25 words, about what you see. Say building or structure, never home or house. Don't say what caused it. Don't use dashes."""

def pictures(folder, town_dir, n, outline):
    """The only two files the checker can read: both photos, enlarged, with the outline. Nothing in the folder tells the score."""
    shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder); p = [tuple(16 * float(v) for v in q.split(",")) for q in outline.split()]
    for a, b in (("a", "august.jpg"), ("b", "after.jpg")):
        im = Image.open(f"{town_dir}/sq/{n}-{a}.jpg").resize((640, 640), Image.LANCZOS); ImageDraw.Draw(im).line(p, fill=(255, 225, 77), width=2); im.save(f"{folder}/{b}", quality=92)

def look(folder, august, after):
    t = time.time(); d = call(f"Read august.jpg (taken {said(august)}) and after.jpg (taken {said(after)}) in the current folder, both of them, then answer.", LOOK, LOOK_SYSTEM, "Read", folder)
    s = " ".join(str(d["sentence"]).split())
    if d["call"] not in ("gone", "standing", "unclear") or not s: raise RuntimeError("the answer had an unknown form")
    return d["call"], s, round(time.time() - t, 1)

# ---- the brief ----
MEASURES = ("scored", "looks_gone", "needs_a_person", "checked_by_claude")
BRIEF = dict(type="object", additionalProperties=False, required=["text", "numbers"], properties=dict(text=dict(type="string", maxLength=900), numbers=dict(type="array", items=dict(type="object", additionalProperties=False,
        required=["number", "measure", "street"], properties=dict(number=dict(type="integer"), measure=dict(type="string", enum=list(MEASURES)), street=dict(type=["string", "null"]))))))
BRIEF_SYSTEM = """You write a short brief for an emergency manager from counts of buildings by street. Write 2 to 4 plain sentences: which street to look at first, the total for the town, and which cases a person still has to look at.
looks_gone means the building stood in August and looks gone after Hurricane Helene. These are leads from photos, not confirmed damage, so say "look gone". needs_a_person means the photos don't settle it. If needs_a_person is 0 for the town, leave that count out, and say that a person should check the listed buildings before acting on them. Never suggest that nobody has to look.
Write every count as digits, and use only counts that are in the data. Don't add, subtract or compare counts, and don't use words such as most, half, all, none, one or dozens for a count. Name a street in the same sentence as its count, spelled as in the data.
List every count you used in numbers, with its measure and its street, or null for the whole town.
Say buildings or structures, never homes or houses. Never say destroyed. Don't say what caused a loss. Don't use dashes as punctuation. Don't give dates."""
WORDS = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred dozen dozens half most majority highest worst none all every twice".split()

def check_brief(d, counts):
    """What is wrong with the brief, as a list of sentences; empty if every number in it matches the records."""
    text = " ".join(str(d.get("text", "")).split()); bad = []; streets = sorted((s for s in counts["streets"]), key=len, reverse=True)
    S = [s for s in re.split(r"(?<=[.!?])\s+", text) if s]
    if not 2 <= len(S) <= 4: bad.append(f"It has {len(S)} sentences instead of 2 to 4.")
    if re.search(r"\b(homes?|houses?|destroyed)\b", text, re.I) or re.search("[\u2013\u2014]", text): bad.append("It uses a word or dash that isn't allowed.")
    true = lambda c: (counts["streets"].get(c["street"], {}) if c["street"] else counts["total"]).get(c["measure"])
    claims = d.get("numbers") or []
    for c in claims:
        v = true(c)
        if v is None: bad.append(f"{c['street']} is not in the records.")
        elif v != c["number"]: bad.append(f"It gives {c['number']} for {c['measure']} on {c['street'] or 'the whole town'}, and the records say {v}.")
    for s in S:
        here, rest = set(), s
        for q in streets:                                                      # a street's own number, as in 5th Avenue East, is not a count
            if q in rest: here.add(q); rest = rest.replace(q, " ")
        for x in re.findall(r"\d[\d,.]*", rest):
            x = x.rstrip(".,"); n = int(x.replace(",", "")) if re.fullmatch(r"\d[\d,]*", x) else None
            if n is None or not any(c["number"] == n and true(c) == n and (not c["street"] or c["street"] in here) for c in claims): bad.append(f'The number {x} in "{s[:80]}" does not match a count that was listed with its street.')
        w = [x for x in re.findall(r"[a-z]+", rest.lower()) if x in WORDS]
        if w: bad.append(f"It counts in words ({', '.join(w)}), which can't be checked.")
    return bad

def brief(town, counts, folder, tell):
    """Two tries at most. Returns (text, None) or (None, why)."""
    os.makedirs(folder, exist_ok=True); data = json.dumps(dict(town=town, total=counts["total"], streets=[dict(street=k, **v) for k, v in counts["order"] if v["looks_gone"] or v["needs_a_person"]][:15], open_cases=counts["open"][:20]), ensure_ascii=False)
    more, why = "", ""
    for k in (1, 2):
        try: d = call("The data:\n" + data + more, BRIEF, BRIEF_SYSTEM, "", folder)
        except Exception as e: why = f"Claude did not answer: {e}"; tell(k, why); continue
        bad = check_brief(d, counts)
        if not bad: return " ".join(d["text"].split()), None
        why = " ".join(bad); tell(k, why); more = "\n\nYour last text was:\n" + str(d.get("text")) + "\nA script refused it: " + why + "\nWrite it again."
    return None, why
