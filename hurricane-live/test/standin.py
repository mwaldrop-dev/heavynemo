#!/usr/bin/python3
"""TEST ONLY. Takes the place of the Claude command line so that the checker and brief steps can be tested while it isn't signed in.
It does not look at pictures: its calls are made up. The page shows a yellow bar while it is in use, and its records go to a separate data folder.
It checks that it is called as the real one would be: only two pictures in the folder, Read as the only tool, no score anywhere."""
import sys, os, json, time, re, zlib
a = sys.argv[1:]
if a[:2] == ["auth", "status"]: print(json.dumps(dict(loggedIn=True, authMethod="test"))); sys.exit()
say = lambda o: (print(json.dumps(dict(type="result", is_error=False, structured_output=o))), sys.exit())
def fail(w): print(json.dumps(dict(type="result", is_error=True, result=w))); sys.exit(1)
opt = lambda k: a[a.index(k) + 1]; p = sys.stdin.read(); assert "-p" in a and "--restricted" in a and "--safe-mode" in a; props = json.loads(opt("--json-schema"))["properties"]
if "call" in props:
    if sorted(os.listdir(".")) != ["after.jpg", "august.jpg"] or opt("--tools") != "Read": fail("wrong folder or tools")
    if re.search(r"score|rank|0\.\d", p + opt("--system-prompt") + os.getcwd()): fail("the score leaked")
    time.sleep(1.5); k = zlib.crc32(os.path.basename(os.getcwd()).encode()) % 7
    if k == 6 or os.environ.get("STANDIN_FAIL") and k % 2: fail("made-up failure")
    c = ["gone", "standing", "unclear"][k % 3]; say(dict(call=c, sentence=f"Test answer, no picture was looked at: {c}."))
time.sleep(1); d = json.loads(p.split("The data:\n")[1].split("\n")[0]); s, t = d["streets"][0], d["total"]; bad = "refused it" not in p or bool(os.environ.get("STANDIN_FAIL"))      # STANDIN_FAIL=1: some checks fail, and the brief is wrong twice
n = s["looks_gone"] + (1 if bad else 0)                                        # the first try has a wrong number on purpose
say(dict(text=f"Test text: start on {s['street']}, where {n} of {s['scored']} buildings look gone. Across {d['town']}, {t['looks_gone']} of {t['scored']} buildings look gone. A person still has to look at {t['needs_a_person']}.",
    numbers=[dict(number=n, measure="looks_gone", street=s["street"]), dict(number=s["scored"], measure="scored", street=s["street"]), dict(number=t["looks_gone"], measure="looks_gone", street=None), dict(number=t["scored"], measure="scored", street=None), dict(number=t["needs_a_person"], measure="needs_a_person", street=None)]))
