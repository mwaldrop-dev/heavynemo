"""Check the speed test's behaviour through the page: messages while it runs, cancelling, and refusals. The page must be running.

Usage: check_speed.py [PORT] [CANCEL_SIZE]   (CANCEL_SIZE: number of the size to cancel, default 1 for 1 million)
"""
import json
import sys
import time
import urllib.error
import urllib.request

sys.dont_write_bytecode = True
from engine import my_turn                               # noqa: E402
from tiles import connect                                # noqa: E402

PORT, SIZE = sys.argv[1] if len(sys.argv) > 1 else "8770", int(sys.argv[2]) if len(sys.argv) > 2 else 1
bad = 0


def ask(path, post=False, head=None):
    h = head if head is not None else {"X-Speed-Test": "1"} if post else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", method="POST" if post else "GET", headers=h)) as f:
            return f.status, json.loads(f.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def ok(name, test, note=""):
    global bad
    bad += not test
    print(f"  {'ok ' if test else 'BAD'} {name} {note}", flush=True)


def until(test, most=60):
    end = time.monotonic() + most
    while time.monotonic() < end:
        s = ask("/speed/state")[1]
        if test(s):
            return s
        time.sleep(0.05)
    raise SystemExit(f"waited {most} s in vain: {s}")


def busy_queries():
    h = connect("heavyai")
    q = [x.query_session_id for x in h.client.get_queries_info(h.session) if x.db_name and x.query_session_id != h.session]
    h.close()
    return q


for engine in ("plain", "cugeo"):
    print("cancel while", engine, "works")
    ask(f"/speed/start?task=0&size={SIZE}", True)
    until(lambda s: s.get("phase") == engine and s["elapsed"] > 0.2)
    t = time.monotonic()
    code, d = ask("/search?tile=100")
    ok("a map click is told at once", code == 503 and "speed test is running" in d["error"] and time.monotonic() - t < 1, d)
    agent = connect("imagery")
    try:
        with my_turn(agent):
            ok("another program is told at once", False)
    except RuntimeError as e:
        ok("another program is told at once", "speed test is running" in str(e))
    ok("a second test is refused", ask("/speed/start?task=1&size=0", True)[0] == 409)
    t = time.monotonic()
    ask("/speed/stop", True)
    s = until(lambda s: not s["running"])
    ok("cancelled, no comparison", s["end"] == "stopped" and not (s["results"].get("plain") and s["results"].get("cugeo")), f"ended after {time.monotonic() - t:.1f} s")
    ok("HeavyDB works on nothing any more", not busy_queries())
    ok("a map click works again", "matches" in ask("/search?tile=100")[1])
print("refusals")
for path, post, head, want in (("/speed/start?task=0&size=0", True, {}, 403), ("/speed/stop", True, {}, 403), ("/speed/start?task=0&size=0", False, None, 404),
                               ("/speed/start?task=2&size=0", True, None, 400), ("/speed/start?task=0&size=4", True, None, 400), ("/speed/start?task=0", True, None, 400),
                               ("/speed/start?task=0&size=0;DROP", True, None, 400), ("/speed/start?task=buffer&size=0", True, None, 400), ("/speed/x", True, None, 404), ("/speed.py", False, None, 404),
                               ("/speed/start?task=0&size=0", True, {"X-Speed-Test": "1", "Host": "example.com"}, 403)):
    code, d = ask(path, post, head)
    ok(f"{'POST' if post else 'GET '} {path}", code == want, f"{code} {d.get('error', '')}")
ok("nothing was started by them", not ask("/speed/state")[1]["running"])
print("ALL OK" if not bad else f"{bad} BAD")
raise SystemExit(bool(bad))
