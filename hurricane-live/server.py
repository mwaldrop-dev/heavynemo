"""The live demo's page and its run: GPU scoring (gpu.py) -> finder records in GeoNeMo -> Claude checks -> Claude's brief. 127.0.0.1 only.
Runs in GeoNeMo's own Python, because it files and reads records with GeoNeMo's client. Nothing here is a replay: every event comes from the running work."""
import os, re, sys, json, time, threading, subprocess, collections, hashlib
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"): os.environ.pop(k, None)
from geonemo.client import ArtifactDraft, ArtifactQuery, EvidenceRef, Source
from geonemo.client.artifacts import Measure, stable_artifact_id
from geonemo.client.client import GeoNeMoClient
import claude_calls as K

HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.environ.get("HL_DATA", "/opt/hurricane-live"); PORT = int(os.environ.get("HL_PORT", "8780"))
CUT = .3; CHECKS = int(os.environ.get("HL_CHECKS", "12")); AT_ONCE = 4; FILERS = 6
TOWNS = {t["key"]: t for t in json.load(open(DATA + "/towns/index.json"))}; FULL = {k: json.load(open(f"{DATA}/towns/{k}/town.json")) for k in TOWNS}
clock = lambda: time.clock_gettime(time.CLOCK_MONOTONIC_RAW)
WORDS = dict(gone="looks gone", standing="is standing", unclear="can't be called from the photos")
NOROAD = "no named road"

# ---- the GPU program ----
class Gpu:
    def __init__(s): s.ready = None; s.dead = None; s.q = None; s.state = "loading"; s.p = subprocess.Popen(["/opt/coast-damage/venv/bin/python", "-u", HERE + "/gpu.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(DATA + "/logs/gpu.log", "a"), text=True, start_new_session=False); threading.Thread(target=s.read, daemon=True).start()
    def read(s):
        for line in s.p.stdout:
            d = json.loads(line)
            if d["t"] == "ready": s.ready = d["seconds"]; s.state = "ready"; print(f"The model is loaded and ready ({s.ready} s).", flush=True)
            elif d["t"] == "stop": s.dead = d["why"]
            elif s.q: s.q(d)
        s.dead = s.dead or "The GPU program ended. See logs/gpu.log."; s.state = "stopped"; print("GPU program stopped:", s.dead, flush=True)
        if s.q: s.q(dict(t="stop", why=s.dead))
gpu = Gpu()

# ---- is Claude connected? ----
class Claude:
    def __init__(s): s.ok, s.why, s.at = False, "Looking for the Claude command line.", 0; s.l = threading.Lock(); threading.Thread(target=s.look, daemon=True).start()
    def look(s):
        with s.l:
            if time.time() - s.at > 3: s.ok, s.why = K.signed_in(); s.at = time.time()
        return s.ok
    def soon(s):
        if not s.ok and time.time() - s.at > 30 and not s.l.locked(): threading.Thread(target=s.look, daemon=True).start()
claude = Claude()

# ---- one run ----
class Run:
    def __init__(s, key):
        s.key, s.T = key, FULL[key]; s.at = datetime.now(timezone.utc); s.id = f"{s.at:%Y%m%d-%H%M%S}-{key}"; s.project = "helene-live-" + s.id; s.t0 = clock()
        s.events = []; s.l = threading.Condition(); s.over = False; s.error = None; s.score = {}; s.fid = {}; s.cid = {}; s.call = {}; s.filed = [threading.Event() for _ in s.T["b"]]; s.bad = 0; s.scored = threading.Event(); s.clean = threading.Event()
        s.gkb = GeoNeMoClient("http://127.0.0.1:8101", project_id=s.project, timeout=30).gkb; s.pool = ThreadPoolExecutor(FILERS); s.nf = 0; s.f0 = None; s.gpu = {}
        s.say("start", run=s.id, town=key, n=s.T["n"], at=s.at.isoformat())
    def say(s, t, **k):
        with s.l: s.events.append(dict(k, t=t, s=round(clock() - s.t0, 2))); s.l.notify_all()
    def go(s):
        try: s.work()
        except Exception as e:
            s.error = (str(e) if type(e) is RuntimeError else f"{type(e).__name__}: {e}")[:300]; print("run failed", s.id, s.error, flush=True); s.say("error", text=s.error)
        finally:
            gpu.q = None; s.over = True; s.say("done", seconds=round(clock() - s.t0, 1), ok=not s.error); s.pool.shutdown(wait=False, cancel_futures=True)
            os.makedirs(DATA + "/runs", exist_ok=True); json.dump(s.events, open(f"{DATA}/runs/{s.id}.json", "w"))

    # 1. score
    def heard(s, d):
        if d["t"] == "scores":
            if s.f0 is None: s.f0 = clock()
            for i, after, aug, rank in d["items"]: s.score[i] = (after, aug, rank); s.pool.submit(s.find, i)
            s.say("scores", items=d["items"], done=d["done"], seconds=d["seconds"])
        elif d["t"] == "scored": s.gpu = d; s.say("scored", **{k: v for k, v in d.items() if k != "t"}); s.scored.set()
        elif d["t"] == "clean": s.clean.set()
        elif d["t"] == "rest": s.say("rest", seconds=d["seconds"])
        elif d["t"] == "stop": s.error = s.error or "The GPU part stopped: " + d["why"]; s.scored.set(); s.clean.set()

    # 2. the finder's records
    def name(s, i): return f"{s.T['name']} building {i + 1}"
    def draft(s, i, **k):
        b = s.T["b"][i]; ring = [[round(s.T["lon"] + float(x) / s.mx, 7), round(s.T["lat"] - float(y) / 110900, 7)] for x, y in (p.split(",") for p in b["p"].split())]
        return ArtifactDraft(project_id=s.project, evidence=[EvidenceRef(uri=b["ua"], role="before", media_type="image/tiff"), EvidenceRef(uri=b["ub"], role="after", media_type="image/tiff")], geometry=dict(type="Polygon", coordinates=[ring]),
            subject="building:" + b["id"], place_names=[s.T["name"], b["road"] or NOROAD], valid_time={"from": b["b"] + "T00:00:00Z", "to": None}, run=dict(id=s.id, town=s.key, building=i + 1), **k)
    @property
    def mx(s): import math; return 111320 * math.cos(math.radians(s.T["lat"]))
    def find(s, i):
        after, aug, rank = s.score[i]; b = s.T["b"][i]; listed = rank > CUT; where = f"{b['road'] or NOROAD}, {s.T['name']}"
        say = "may be gone" if listed else "is not on the list"; aid = stable_artifact_id(f"{s.project}/finder/{b['id']}")
        d = s.draft(i, kind="inference", artifact_id=aid, title=f"{s.name(i)} {say}", source=Source("damage-finder", "clay-v1.5+state_both_dates"), confidence=round(rank if listed else 1 - rank, 3),
            summary=f"{where}: " + ("the scorer says a building stood here in August and is gone after Hurricane Helene." if listed else "the scorer does not list this building."),
            finding=f"Rank {rank:.3f} = after score {after:.3f} x (1 - August score {aug:.3f}). A score near 1 means that no building stands there. " + (f"Ranks above {CUT} are listed as leads to check." if listed else f"Only ranks above {CUT} are listed. This does not say that the building is undamaged."),
            measures=dict(rank=Measure(rank, method="after score x (1 - August score)"), after_score=Measure(after, method="logistic regression on Clay v1.5 features"), august_score=Measure(aug, method="logistic regression on Clay v1.5 features")),
            limitations=[f"Compares photos of {K.said(b['a'])} and {K.said(b['b'])}. It doesn't show what caused a loss.", "The scorer learned from labels that Claude made by eye. Nobody checked on the ground.", "Doesn't grade partial damage or show flooding.", "The links open NOAA's whole photo tiles. The scorer saw a 40 meter square cut from each."],
            tags=["finder", "gone" if listed else "not-listed"])
        for k in range(3):
            try: s.gkb.contribute(d); break
            except Exception as e:
                if k == 2: print("filing failed", i, type(e).__name__, str(e)[:200], flush=True); s.say("file_failed", i=i); s.bad += 1; return
                time.sleep(.5 + k)
        with s.l: s.fid[i] = aid; s.nf += 1; n = s.nf
        s.filed[i].set(); s.say("filed", i=i, n=n, seconds=round(clock() - s.f0, 2))

    # 3. the checker
    def check(s, i):
        b = s.T["b"][i]; s.say("looking", i=i); folder = f"{HERE}/work/{s.id}/{hashlib.sha256(b['id'].encode()).hexdigest()[:10]}"
        try: K.pictures(folder, f"{DATA}/towns/{s.key}", i, b["q"]); call, why, sec = K.look(folder, b["a"], b["b"])
        except Exception as e: s.say("check_failed", i=i, why=("No answer in time." if isinstance(e, subprocess.TimeoutExpired) else str(e))[:200]); return False
        if not s.filed[i].wait(60): s.say("check_failed", i=i, why="The finder's record was not filed, so the check has nothing to answer."); return False
        aid = stable_artifact_id(f"{s.project}/checker/{b['id']}"); same = call == "gone"; f = s.fid[i]
        d = s.draft(i, kind="assertion", artifact_id=aid, title=f"{s.name(i)} {WORDS[call]}", summary=why, source=Source("damage-checker", "stand-in for tests" if K.STANDIN else "claude"), confidence=.5 if call == "unclear" else .9,
            finding=f"{why} The finder had listed this building as possibly gone.", supersedes=[] if same else [f], relations=[dict(type="confirms", target=f)] if same else [],
            limitations=["Judged by eye from two aerial photos, without seeing the score, and not on site."], tags=["checker", call])
        try: s.gkb.contribute(d)
        except Exception as e: print("checker filing failed", i, e, flush=True); s.say("check_failed", i=i, why="Claude answered, but GeoNeMo did not take the record."); return False
        s.cid[i] = aid; s.call[i] = call; s.say("check", i=i, call=call, why=why, seconds=sec, same=same, id=aid); return True

    # 4. what the records say now, read back from GeoNeMo
    def records(s, want):
        for _ in range(120):
            out, since = {}, None
            while True:                                                        # 500 at most in one answer
                h = s.gkb.query(ArtifactQuery(project_id=s.project, limit=500, sort="created_asc", created_from=since)).hits; m = [x.metadata for x in h]; new = [x for x in m if x["artifact_id"] not in out]; out.update({x["artifact_id"]: x for x in m})
                if len(h) < 500 or not new: break
                since = datetime.fromisoformat(m[-1]["created_at"].replace("Z", "+00:00"))
            if len(out) >= want: return list(out.values())
            time.sleep(.5)
        raise RuntimeError(f"GeoNeMo gave back {len(out)} of {want} records")
    def counts(s):
        R = [m for m in s.records(len(s.fid) + len(s.cid)) if (m.get("subject") or "").startswith("building:")]; old = {x for m in R for x in m.get("supersedes") or []}; echo = {m["artifact_id"] for m in R if any(r["type"] == "confirms" for r in m.get("relations") or [])}
        zero = lambda: dict(scored=0, looks_gone=0, needs_a_person=0, checked_by_claude=0); st, tot, op, use = collections.defaultdict(zero), zero(), [], []
        for m in R:
            road = m["place_names"][1]; tags = m["tags"]
            if "checker" in tags: st[road]["checked_by_claude"] += 1; tot["checked_by_claude"] += 1
            if m["artifact_id"] in old | echo: continue
            for c in (st[road], tot):
                c["scored"] += 1
                if "gone" in tags: c["looks_gone"] += 1
                if "unclear" in tags: c["needs_a_person"] += 1
            if "unclear" in tags: op.append(dict(street=road, what_claude_saw=m["summary"]))
            if "gone" in tags or "unclear" in tags: use.append(m["artifact_id"])
        order = sorted(st.items(), key=lambda x: (-x[1]["looks_gone"], -x[1]["needs_a_person"], x[0])); named = [x for x in order if x[0] != NOROAD]
        return dict(total=tot, streets=dict(st), order=named + [x for x in order if x[0] == NOROAD], open=op, use=use)

    def work(s):
        connected = claude.look(); s.say("claude", ok=connected, why=claude.why)
        gpu.q = s.heard; gpu.p.stdin.write(json.dumps(dict(town=s.key)) + "\n"); gpu.p.stdin.flush(); s.scored.wait()
        if s.error: raise RuntimeError(s.error)
        L = sorted((i for i, v in s.score.items() if v[2] > CUT), key=lambda i: abs(s.score[i][2] - .5)); pick = L[:CHECKS]
        s.say("queue", items=pick, listed=len(L), connected=connected); good = 0; back = []
        if connected and pick:
            t = clock()
            with ThreadPoolExecutor(AT_ONCE) as ex: back = list(ex.map(s.check, pick)); good = sum(back)
            s.say("checked", n=good, failed=len(pick) - good, seconds=round(clock() - t, 1))
        for e in s.filed:                                                      # every record filed, or known to have failed
            while not e.wait(1):
                if s.nf + s.bad >= s.T["n"]: break
                if clock() - s.f0 > 600: raise RuntimeError("Filing took more than 10 minutes.")
        s.say("filed_all", n=s.nf, failed=s.bad, seconds=[e for e in s.events if e["t"] == "filed"][-1]["seconds"] if s.nf else 0)
        t = clock(); c = s.counts(); s.say("counts", total=c["total"], streets=[dict(street=k, **v) for k, v in c["order"]], seconds=round(clock() - t, 2))
        if not connected: s.say("brief_skipped", why="No brief was written, because Claude is not connected.")
        elif s.bad: s.say("brief_skipped", why=f"No brief was written, because {s.bad} records are missing from GeoNeMo.")
        elif pick and not good: s.say("brief_skipped", why="No brief was written, because none of Claude's checks came back.")
        else:
            t = clock(); s.say("brief_writing"); text, why = K.brief(s.T["name"], c, f"{HERE}/work/{s.id}/brief", lambda k, w: s.say("brief_refused", n=k, why=w))
            if text:
                aid = stable_artifact_id(f"{s.project}/brief"); s.gkb.contribute(ArtifactDraft(kind="assertion", document_type="summary", project_id=s.project, artifact_id=aid, title=f"{s.T['name']}, live run {s.id}", summary=text, finding=text, confidence=.8,
                    source=Source("damage-brief-writer", "stand-in for tests" if K.STANDIN else "claude"), derived_from=c["use"], place_names=[s.T["name"]], tags=["brief"], run=dict(id=s.id, town=s.key),
                    limitations=["Covers only mapped buildings of at least 40 square meters with a whole picture in both months.", "Based on aerial photos, with no visits or damage records.", "Doesn't say what caused a loss."]))
                s.say("brief", text=text, n=len(c["use"]), id=aid, seconds=round(clock() - t, 1))
            else: s.say("brief_failed", why=why, seconds=round(clock() - t, 1))
        s.clean.wait(90)
        if s.error: raise RuntimeError(s.error)
        s.say("gpu", max_c=s.gpu["max_c"], max_mib=s.gpu["max_mib"], clean=s.clean.is_set())

    def history(s, i):
        """The records of one building, read from GeoNeMo now."""
        out = []
        for a in (s.fid.get(i), s.cid.get(i)):
            r = a and s.gkb.get(a)
            if r: m = r.metadata; out.append({k: m.get(k) for k in ("artifact_id", "title", "summary", "created_at", "source", "tags", "supersedes", "relations", "limitations", "measures", "evidence")} | dict(hash=r.content_hash))
        return dict(records=out, project=s.project)

run, lock = None, threading.Lock()

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"; HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
    def log_message(s, *a): pass
    def send(s, body, kind="application/json", code=200, keep=False):
        body = body if isinstance(body, bytes) else (json.dumps(body, ensure_ascii=False) if kind == "application/json" else body).encode()
        s.send_response(code); s.send_header("Content-Type", kind + ("; charset=utf-8" if "image" not in kind else "")); s.send_header("Content-Length", str(len(body))); s.send_header("Cache-Control", "max-age=3600" if keep else "no-store"); s.send_header("X-Content-Type-Options", "nosniff"); s.end_headers()
        if s.command != "HEAD": s.wfile.write(body)
    def do_GET(s):
        try: s.get()
        except (BrokenPipeError, ConnectionResetError): pass
        except Exception as e: print("page error", s.path, type(e).__name__, e, flush=True); s.send(dict(error="This part of the page did not load. See the window where the demo runs."), code=500)
    def get(s):
        if s.headers.get("Host") not in s.HOSTS: return s.send(dict(error="Open the page at http://127.0.0.1:%d" % PORT), code=403)      # a web site elsewhere cannot reach the demo under its own name
        p, _, q = s.path.partition("?")
        if p == "/": return s.send(open(HERE + "/page.html", encoding="utf-8").read(), "text/html")
        if p == "/api/status":
            claude.soon(); return s.send(dict(app="hurricane-live", towns=list(TOWNS.values()), gpu=gpu.state, gpu_why=gpu.dead, load=gpu.ready, claude=claude.ok, claude_why=claude.why, standin=K.STANDIN, run=run and run.id, busy=bool(run and not run.over), checks=CHECKS, cut=CUT))
        if p == "/api/events":
            m = re.fullmatch(r"run=([\w-]+)&since=(\d+)", q)
            if not (m and run and m[1] == run.id): return s.send(dict(error="That run is not here any more."), code=404)
            n = int(m[2])
            with run.l:
                if len(run.events) <= n and not run.over: run.l.wait(5)
                return s.send(dict(events=run.events[n:], next=len(run.events), over=run.over))
        if m := re.fullmatch(r"/api/town/(\w+)", p):
            if m[1] in FULL: return s.send(FULL[m[1]])
        if p == "/api/building" and (m := re.fullmatch(r"run=([\w-]+)&i=(\d+)", q)) and run and run.id == m[1]: return s.send(run.history(int(m[2])))
        if (m := re.fullmatch(r"/img/(\w+)/(map-[ab]|sq/\d+-[ab])\.jpg", p)) and m[1] in FULL and os.path.exists(f := f"{DATA}/towns/{m[1]}/{m[2]}.jpg"): return s.send(open(f, "rb").read(), "image/jpeg", keep=True)
        s.send(dict(error="Not found"), code=404)
    def do_POST(s):
        global run
        body = s.rfile.read(min(int(s.headers.get("Content-Length") or 0), 1000))
        if s.headers.get("Host") not in s.HOSTS or s.headers.get("Origin", f"http://{s.headers.get('Host')}") != f"http://{s.headers.get('Host')}" or s.headers.get("Content-Type") != "application/json" or s.path != "/api/start": return s.send(dict(error="Not allowed"), code=403)
        try: key = json.loads(body)["town"]
        except Exception: key = None
        if key not in FULL: return s.send(dict(error="Pick a town first."), code=400)
        with lock:
            if run and not run.over: return s.send(dict(error=f"A run is already going in {run.T['name']}. Wait until it is finished.", run=run.id), code=409)
            if gpu.state != "ready": return s.send(dict(error="The model is still loading." if gpu.state == "loading" else "The GPU part has stopped: " + str(gpu.dead)), code=503)
            run = Run(key); threading.Thread(target=run.go, daemon=True).start()
        print("run", run.id, flush=True); s.send(dict(run=run.id))

if __name__ == "__main__":
    try: srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    except OSError: gpu.p.kill(); raise SystemExit(f"Port {PORT} is already in use.")
    print(f"The page is at http://127.0.0.1:{PORT}. The model is loading.", flush=True); srv.serve_forever()
