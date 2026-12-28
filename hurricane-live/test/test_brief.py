"""The script that checks the brief's numbers, on made-up briefs. No GPU, no GeoNeMo, no Claude."""
import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); sys.dont_write_bytecode = True
from claude_calls import check_brief
c = lambda s, g, p: dict(scored=s, looks_gone=g, needs_a_person=p, checked_by_claude=0)
K = dict(total=c(138, 20, 3), streets={"5th Avenue East": c(12, 6, 1), "Main Street": c(9, 4, 0)})
N = lambda n, m, s=None: dict(number=n, measure=m, street=s)
good = dict(text="Start on 5th Avenue East, where 6 of 12 buildings look gone. Across the town, 20 of 138 buildings look gone. A person still has to look at 3.",
            numbers=[N(6, "looks_gone", "5th Avenue East"), N(12, "scored", "5th Avenue East"), N(20, "looks_gone"), N(138, "scored"), N(3, "needs_a_person")])
def but(old, new, nums=None): return dict(text=good["text"].replace(old, new), numbers=nums or good["numbers"])
cases = [("good", good, True), ("wrong number in the text", but("6 of 12", "7 of 12"), False), ("wrong number claimed too", but("6 of 12", "7 of 12", [N(7, "looks_gone", "5th Avenue East")] + good["numbers"][1:]), False),
         ("true number, other street", but("5th Avenue East", "Main Street"), False), ("street not in the records", but("x", "x", good["numbers"] + [N(2, "looks_gone", "Ocean Road")]), False),
         ("count in words", but("at 3.", "at three."), False), ("homes", but("6 of 12 buildings", "6 of 12 homes"), False), ("decimal", but("20 of 138", "14.5% of 138"), False), ("one sentence", dict(text="20 buildings look gone.", numbers=[N(20, "looks_gone")]), False)]
bad = 0
for name, d, want in cases:
    r = check_brief(d, K); ok = (not r) == want; bad += not ok; print("ok  " if ok else "FAIL", name, r[:1])
sys.exit(bad)
