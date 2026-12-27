"""Turn the recordings of record.py into the video: camera moves, callouts, pointer and captions, drawn frame by frame.

Usage: build.py REC OUT.mp4 [--stills DIR]     --stills: only one picture per caption and scene, for checking
The story follows Mike's outline of 26 December 2026. Every number in a caption is read from the recording (outline.json, clip.json)
or, for the server, from the saved results of its speed test (AWS), never typed in here. The exception is the laptop's range, "about 4 to 10 times", from docs/RESULTS.md.
The film is drawn in SEGMENTS pieces at the same time and then joined.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT, REC, OUT = Path("/opt/demo-video"), Path(sys.argv[1]).resolve(), Path(sys.argv[2])
STILLS = Path(sys.argv[4]) if len(sys.argv) > 4 else None
os.environ["FONTCONFIG_FILE"] = str(ROOT / "fonts.conf")
W, H, FPS, PW, PH, VIEW = 1920, 1080, 30, 1366, 669, 940
FULL = (PW / 2, PH / 2, PW)
AWS = json.loads((Path(__file__).resolve().parents[2] / "docs/results-aws-2026-12-27/speed-page-20261227-162329.json").read_text())   # the demo page's speed test on the server
O = json.loads((REC / "outline.json").read_text()); SEGMENTS, SEG = 5, os.environ.get("SEG")
n = lambda v: f"{v:,}"
ms = lambda v: f"{int(v + 0.5)} ms" if v < 1000 else f"{v / 1000:.2f} s"
sec = lambda s: f"{s:.2f} s" if s < 10 else f"{s:.1f} s" if s < 60 else f"{int(s // 60)} min {int(s % 60):02d} s"


def reading(text):
    """Seconds a caption stays: enough for slow reading at 130 words a minute, at least 5."""
    return max(5.0, 1.0 + 0.42 * len(re.sub("<[^>]+>", "", text).split()))


def around(*boxes, pad=24, least=430):
    """A camera (centre x, centre y, width) that holds these boxes of the page."""
    x0, y0 = min(b[0] for b in boxes) - pad, min(b[1] for b in boxes) - pad
    x1, y1 = max(b[0] + b[2] for b in boxes) + pad, max(b[1] + b[3] for b in boxes) + pad
    w = min(PW, max(least, x1 - x0, (y1 - y0) * W / VIEW)); h = w * VIEW / W
    return (min(max((x0 + x1) / 2, w / 2), PW - w / 2), min(max((y0 + y1) / 2, h / 2), PH - h / 2), w)


SCENES = []


def scene(part, img, *beats, **more):
    """beats: (caption, camera, [boxes to outline], [seconds])."""
    t, out = 0.0, []
    for cap, cam, *rest in beats:
        d = rest[1] if len(rest) > 1 and rest[1] else reading(cap); out.append(dict(t=t, d=d, cap=cap, cam=cam, boxes=rest[0] if rest else [])); t += d
    SCENES.append(dict(part=part, img=img, beats=out, dur=t, **more))


def frames_of(clip):
    j = json.loads((REC / clip / "clip.json").read_text()); return j, [(f"{clip}/{f}", t) for f, t in j["frames"]]


def at(frames, t):
    """The frame on screen at time t of the recording."""
    lo = frames[0][0]
    for f, ft in frames:
        if ft > t:
            break
        lo = f
    return lo


def speed_run(name):
    """What one recorded speed test measured."""
    j, fr = frames_of(name); r = j["state"]["results"]; a, b = r["cugeo"], r["plain"]; ph = {p: t for t, p in j["phases"]}
    assert j["state"]["end"] == "done" and a["rows"] == b["rows"], name
    apart = abs(a["area_m2"] - b["area_m2"]) / b["area_m2"]; load = [v for t, v in j["load"] if ph["plain"] + 0.3 < t < ph["plain"] + b["seconds"] - 0.3]
    return dict(j=j, fr=fr, cugeo=a["seconds"], plain=b["seconds"], ratio=b["seconds"] / a["seconds"], rows=a["rows"], part=round(1 / apart) if apart else None,
                cores=sum(load) / len(load) if load else None, t0=j["clicked"], end=j["phases"][-1][0], **{"at_" + k: v for k, v in ph.items()})


def presses(events, start, first=None):
    """The pointer's way over the clicks of a recorded clip, and when they come."""
    path = [(0.0, *(first or (events[0][1] - 190, events[0][2] + 70)))]
    for t, x, y, _ in events:
        t -= start; path += [(max(path[-1][0] + 0.05, t - 0.3), x, y), (t + 0.35, x, y)]
    return dict(path=path, clicks=[t - start for t, *_ in events])


def story():
    b, first = O["boxes"], O["answer"]; kept = len(first["matches"]); on = sum(m["known"] > 0 for m in first["matches"])
    title = lambda part, card, d=3.2: scene("", None, ("", FULL, [], d), card=card, title=part)
    # 1. Intro
    scene("", None, ("", FULL, [], 8.0), card="intro")
    # 2. The example
    title("Example", "t-example")
    P = "Example"
    scene(P, None, ("This demo imagines an analyst looking for land use opportunities, using satellite imagery and other data.", FULL, [], 7.5), card="ex1")
    scene(P, None, ("There is already a HeavyDB database for the geospatial data.", FULL, [], 5.0), card="ex2")
    scene(P, None, ("Parts of the GeoNeMo toolkit are added. The aim is fast, interactive analysis for people or AI agents.", FULL, [], 8.0), card="ex3")
    # 3. The question
    title("The question", "t-question", 4.5)
    P = "The question"; j, fr = frames_of("ask"); ev = j["events"]; a = j["answer"]; bx = j["boxes"]; lead = 5.0; t0 = ev[0][0] - lead; took = a["how"]["ms_all"]
    assert (len(a["matches"]), a["nearby"]["buildings"]) == (kept, first["nearby"]["buildings"])
    after = [bx["nums"]]
    way = presses(ev, t0); way["path"] += [(lead + 2.6, 860, 470)]
    scene(P, None, ("The analyst picks a question: quarries. This is the live page, in real time.", FULL, [], lead + 1.6),
          (f"The answer took {took / 1000:.1f} seconds: {kept} places, with {n(a['nearby']['buildings'])} buildings in them or within 500 m.", FULL, after, 8.5),
          clip=dict(frames=fr, map=lambda t: t0 + t), pointer=way, tag="Real time", tag_to=lead + 1.6, cover=lambda t, up=lead + j["answered"] - ev[0][0]: [932, 650, 434, 19, "paper"] if t < up else [1130, 658, 210, 11, "wash"])
    j2, wf = frames_of("walk"); ev2 = j2["events"]; w0 = ev2[0][0] - 3.6; third = ev2[1][0] - w0
    scene(P, None, ("The analyst steps through the places, one at a time.", FULL, [], third + 0.2),
          ("These are leads to check. Some of them are wrong.", FULL, [], 6.0), clip=dict(frames=wf, map=lambda t: w0 + t), pointer=presses(ev2, w0), cover=lambda t, on=ev2[0][0] - w0, off=third: [932, 634, 432, 35, "paper"] if on < t < off else [932, 657, 432, 12, "paper"])   # place 2 has no name, so its card is shorter
    # 4. How it works
    title("How it works", "t-how"); P = "How it works"; u = b["how-clay"]
    scene(P, "how-clay", ("Beforehand, GeoNeMo's pipeline and the Clay model turn each square of the image into numbers, like a fingerprint.", FULL, [u["pic"]], 9.0))
    ranked = f"{n(O['about']['tiles'])}"; u = b["how-rank"]
    scene(P, "how-rank", (f"Then HeavyDB ranks all {ranked} squares with SQL. Bright squares look most like known quarries.", FULL, [], 8.5))
    u = b["how-near"]; scene(P, "how-near", ("Next, HeavyDB calls cuGeo to find the buildings within 500 m of each match. They are orange on the map.", FULL, [], 9.0))
    u = b["how-map"]; scene(P, "how-map", (f"Last, the matches are compared with a public map: {on} are on it, and {kept - on} are not.", FULL, [u["pic"]], 7.5))
    # 5. The parts
    title("The parts", "t-parts"); P = "The parts"; u = b["parts"]
    scene(P, "parts", ("Use the parts you need. Bring your own database.", (1016, 171.5, 700), [u["title"]], 6.5))
    u = b["parts-tools"]; join = lambda *q: [q[0][0], q[0][1], q[0][2], q[-1][1] + q[-1][3] - q[0][1]]
    scene(P, "parts-tools", ("GeoNeMo and cuGeo provide the tools around the database. Clay is an open model.", FULL, [join(u["a"], u["b"], u["c"])], 7.5))
    u = b["parts-db"]; scene(P, "parts-db", ("HeavyDB was already there. It needed code changes to use cuGeo.", FULL, [u["a"]], 7.0))
    # 6. cuGeo
    title("cuGeo", "t-cugeo", 4.5); P = "cuGeo speed test"; q, big = speed_run("speed-0-0"), speed_run("speed-0-3")
    low = lambda t: [745, 590, 618, 40, "paper"]; start = q["fr"][0][0][:-4]; bx = q["j"]["boxes"]
    scene(P, start, ("cuGeo provides GPU acceleration of the core geospatial processing for the database.", FULL, [], 6.0),
          ("The test: draw a 10 m outline around every building, with and without cuGeo.", FULL, [bx["task"]], 7.0),
          ("With cuGeo, the GPU does the geometry. Without it, the CPU does. The first tests are on one laptop, with one run each.", FULL, [join(bx["cugeo"], bx["plain"])], 8.5), ext=".jpg", cover=low)
    lead = 1.5; stop = q["at_plain"] + q["plain"]      # when the measured time is over, go to the result: the page's clock would run on while it fetches the shapes
    scene(P, None, ("First, 100,000 buildings, in real time.", FULL, [], lead + stop - q["t0"] + 2.0), clip=dict(frames=q["fr"], map=lambda t: q["t0"] - lead + t if q["t0"] - lead + t < stop else q["fr"][-1][1] + 1), pointer=press(bx["run"], lead), tag="Real time", tag_to=lead + stop - q["t0"], cover=low)
    scene(P, "speed-0-0", (f"{sec(q['cugeo'])} with cuGeo, {sec(q['plain'])} without: {q['ratio']:.1f} times faster.", FULL, [join(bx["cugeo"], bx["plain"])], 6.0), cover=low)
    fast = 15; run = (big["end"] - big["t0"]) / fast; bx = big["j"]["boxes"]
    scene(P, None, (f"Now all {n(big['rows'])} buildings. The recording is sped up, and the page's clock shows the real time.", FULL, [], lead + run + 1.0),
          clip=dict(frames=big["fr"], map=lambda t: big["t0"] - lead + t if t < lead else big["t0"] + (t - lead) * fast), pointer=press(bx["run"], lead), tag=f"Sped up {fast} times", tag_from=lead, cover=low)
    cu = O["cugeo"]; gpu = cu["buffer"]["gpu_ms"] + cu["join"]["gpu_ms"]; st = first["steps"]; heavy = sum(x["ms"] for x in st) - gpu; assert heavy > 5 * gpu, (heavy, gpu)
    scene(P, "speed-0-3", (f"{sec(big['cugeo'])} with cuGeo, {sec(big['plain'])} without: {big['ratio']:.1f} times faster.", FULL, [join(bx["cugeo"], bx["plain"])], 7.5), cover=low)
    aws = AWS["runs"][f"buffer-{big['rows']}"]
    scene(P, None, (f"On a server with an RTX PRO 6000, the same job takes {aws['cugeo']:.1f} s with cuGeo and {aws['plain']:.1f} s without.", FULL, [], 10.0),
          ("The server's CPU is faster too, so both times drop. The laptop's gain varied between runs, from about 4 to 10 times.", FULL, [], 11.0), card="server")
    scene(P, "speed-0-3", ("This test is almost all geometry. In the quarry question, HeavyDB did most of the work.", FULL, [], 7.5), cover=low)
    # 7. Data
    title("Data sources", "t-data"); P = "Data sources"
    rows = lambda k, name: (lambda i, v: [v[i][1], v[i][2], v[i + 1][1] + v[i + 1][3] - v[i][1], v[i + 1][4]])(*next((i, v) for v in [b[k + "-rows"]] for i, x in enumerate(v) if x[0] == name))
    scene(P, "data-image", ("The image is one Sentinel-2 satellite scene from November 2026. It is what the demo searches.", (948, 260.5, 836), [rows("data-image", "Used for")], 8.0))
    cap = "Overture Maps, a public map, supplies the buildings to count and the land use outlines to compare with."; cam = (934, 267.5, 864)
    scene(P, "data-buildings", (cap, cam, [rows("data-buildings", "Used for")], 6.5), from_cam=cam); scene(P, "data-land", (cap, cam, [rows("data-land", "Used for")], 5.5), from_cam=cam)
    # 8. Credits
    scene("", None, ("", FULL, [], 14.0), card="credits"); scene("", None, ("", FULL, [], 11.0), card="links")


def press(run, when):
    return dict(path=[(0, run[0] + 230, run[1] + 90), (when - 0.4, run[0] + 40, run[1] + 18), (when + 0.6, run[0] + 40, run[1] + 18), (when + 1.5, run[0] + 420, run[1] + 48)], click=when)


def cards():
    title = lambda t, sub="": f'<div class="mid"><h1 class="huge">{t}</h1>{f"<p>{sub}</p>" if sub else ""}</div>'
    box = lambda x, y, w, h, c, head, text, new="": f'<div class="d {new}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;--c:{c}"><b>{head}</b><span>{text}</span></div>'
    arrow = lambda d: f'<path d="{d}" marker-end="url(#tip)"/>'

    def example(k):
        out = [box(100, 150, 470, 170, "#ffcf9f", "Satellite imagery", "the New York area"), box(100, 370, 470, 170, "#ffcf9f", "Other data", "buildings and land use"),
               box(1350, 240, 490, 210, "#f2f4f2", "Analyst or agent" if k > 2 else "Analyst", "looks for land use opportunities")]
        lines = [] if k < 2 else [arrow("M570 235H650V310H722"), arrow("M570 455H650V380H722"), arrow("M1195 345H1342")]
        if k > 1:
            out.append(box(730, 260, 465, 170, "var(--heavydb)", "HeavyDB", "the existing database", "new" if k == 2 else ""))
        if k > 2:
            out.append(box(730, 610, 465, 210, "var(--cugeo)", "GeoNeMo toolkit", "image pipeline, and cuGeo for geometry on the GPU", "new")); lines.append(arrow("M962 604V440"))
        return f'<svg class="ln" viewBox="0 0 1920 940"><defs><marker id="tip" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L8 4L0 8z" fill="#b9c0bc" stroke="none"/></marker></defs>{"".join(lines)}</svg>' + "".join(out)
    big, aws = speed_run("speed-0-3"), AWS["runs"]["buffer-9634452"]; day = time.strftime("%d %B %Y", time.localtime(big["t0"])); short = lambda v: f"{v:.1f} s" if v < 60 else sec(v)
    row = lambda name, gpu, a, b: f"<tr><td><b>{name}</b><br><small>{gpu}</small></td><td>{short(a)}</td><td>{short(b)}</td><td><b>{b / a:.1f} times</b></td></tr>"
    link = lambda t, u: f"<li><b>{t}</b><br>{u}</li>"
    return {
        "intro": title("GeoNeMo &#8211; Open Geospatial Toolkit", "Enables agentic geospatial application development along with GPU processing acceleration of the pipeline."),
        "t-example": title("Demo example:<br>land use analysis"), "ex1": example(1), "ex2": example(2), "ex3": example(3),
        "t-question": title("Where are the quarries, and how many buildings are near them?"), "t-how": title("How it works"), "t-parts": title("The parts"),
        "t-cugeo": title("cuGeo: GPU acceleration", "Even with a modest machine, you can see some of the impact."), "t-data": title("Data sources"),
        "server": f"""<h1>The same test on a server</h1><table class="num sv"><tr><th></th><th>With cuGeo</th><th>Without</th><th>Faster</th></tr>{row("Laptop", "RTX 5000 Ada (16 GB)", big["cugeo"], big["plain"])}{row("AWS server", "RTX PRO 6000 Blackwell Server Edition (96 GB)", aws["cugeo"], aws["plain"])}</table>
          <p class="note">All {n(big["rows"])} buildings, the demo page's speed test, one run each.<br>Laptop {day}, server {AWS["measured"].split(" on ")[1]}.</p>""",
        "credits": """<h1>Credits</h1><div class="cr"><p><b>cuGeo functions in HeavyDB:</b> build on public pull request 1115 by mflaxman10, with local changes.</p><p><b>Model:</b> Clay v1.5 by the Clay project, Apache 2.0.</p>
          <p><b>Satellite image:</b> Contains modified Copernicus Sentinel data 2026.</p><p><b>Buildings and land use:</b> &copy; OpenStreetMap contributors, Overture Maps Foundation, Microsoft, Esri Community Maps contributors (ODbL, CC BY 4.0).</p>
          <p class="big">Independent prototype. Not made or endorsed by NVIDIA. HeavyDB, cuGeo and GeoNeMo are NVIDIA open-source projects.</p></div>""",
        "links": '<h1>More information</h1><ul class="links">' + link("NVIDIA technical blog", "developer.nvidia.com/blog/nvidia-space-computing-platform-expands-computing-in-orbit-<br>and-accelerates-geospatial-agents/") + link("GeoNeMo announcement", "blogs.nvidia.com/blog/geonemo-open-toolkit/")
        + link("NVIDIA space computing", "nvidia.com/en-us/edge-computing/space-computing/") + link("GeoNeMo", "github.com/NVIDIA/GeoNeMo") + link("cuGeo", "github.com/NVIDIA/cuGeo") + link("HeavyDB", "github.com/heavyai/heavydb") + "</ul>"}


PAGE = """<!DOCTYPE html><meta charset="utf-8"><style>
:root{--heavydb:#338bf0;--cugeo:#76b900;--paper:#121413;--wash:#222625}*{box-sizing:border-box;margin:0}body{width:1920px;height:1080px;background:#0b0d0c;color:#f2f4f2;font-family:"Segoe UI";overflow:hidden}
#view{position:absolute;left:0;top:0;width:1920px;height:940px;overflow:hidden;background:#111312}.layer{position:absolute;inset:0;overflow:hidden}.layer img{position:absolute;left:0;top:0;width:1366px;height:669px;transform-origin:0 0}
.o{position:absolute;border:5px solid #fff;border-radius:10px;box-shadow:0 0 0 3px #000a}.shade{position:absolute;box-shadow:0 0 0 4000px #0007;border-radius:10px}
#band{position:absolute;left:0;top:940px;width:1920px;height:140px;background:#0b0d0c;border-top:3px solid #76b900;display:flex;align-items:center;padding:0 48px}#part{width:260px;flex:none;color:#8fd400;font-size:25px;font-weight:600;line-height:1.25;padding-right:28px}#cap{text-wrap:balance;font-size:40px;line-height:1.28;max-width:1540px}
#tag{position:absolute;left:40px;top:36px;background:#ffd21f;color:#000;font-size:40px;font-weight:700;padding:8px 24px;border-radius:10px}
#ptr{position:absolute;width:44px;height:44px;z-index:5}#ring{position:absolute;border:6px solid #ffd21f;border-radius:50%;z-index:4}
.card{position:absolute;inset:0;background:#111312;padding:56px 110px;font-size:36px;line-height:1.35}.card h1{font-size:50px;margin-bottom:30px}.card table{border-collapse:collapse;width:100%}.card td,.card th{padding:12px 16px 12px 0;border-bottom:2px solid #333837;text-align:left;vertical-align:top}.card th{color:#b9c0bc;font-weight:600}
.set td:first-child{width:310px;font-weight:600}.num td:nth-child(n+2),.num th:nth-child(n+2){text-align:right}.card li{margin:0 0 24px;padding-left:10px}.card ul{padding-left:44px}.cr p{margin-bottom:30px;font-size:38px}.big{font-size:42px!important;font-weight:600;margin-top:56px}
.d{position:absolute;background:#222625;border-left:12px solid var(--c);border-radius:14px;padding:26px 30px;display:flex;flex-direction:column;gap:8px}.d b{font-size:44px}.d span{font-size:32px;color:#cfd5d1;line-height:1.3}.d.new{outline:4px solid #76b900;outline-offset:6px}.ln{position:absolute;inset:0}.ln>path{fill:none;stroke:#b9c0bc;stroke-width:5}
.sv{margin-top:70px;font-size:50px}.card .sv td{padding:34px 16px 34px 0;vertical-align:middle}.card .sv td:last-child{color:#8fd400}.sv small{font-size:34px;color:#cfd5d1}.note{margin-top:60px;font-size:32px;color:#b9c0bc}
.cover{position:absolute}
.mid{height:100%;display:flex;flex-direction:column;justify-content:center;gap:40px}.mid p{padding-left:58px;font-size:46px;line-height:1.35;max-width:1500px}.card h1.huge{font-size:92px;line-height:1.12;margin-bottom:0;border-left:14px solid #76b900;padding-left:44px}.mid .say{font-size:50px}
.card ul.links{font-size:33px;line-height:1.3;list-style:none;padding:0}.card ul.links li{margin-bottom:20px;padding:0}.card ul.links b{color:#8fd400}
</style><body><div id="view"></div><div id="band"><div id="part"></div><div id="cap"></div></div><script>
const $=i=>document.getElementById(i), view=$('view');let CARDS={};const cache={};
async function load(u){if(!cache[u]){const i=new Image();i.src=u;await i.decode();cache[u]=i;const k=Object.keys(cache);if(k.length>24)delete cache[k[0]];}return cache[u].cloneNode();}
async function draw(s){const els=[];for(const l of s.layers){const d=document.createElement('div');d.className='layer';d.style.opacity=l.a;
 if(l.card){d.innerHTML='<div class="card">'+CARDS[l.card]+'</div>';}else{const im=await load(l.img),k=1920/l.cam[2],x=-(l.cam[0]-l.cam[2]/2)*k,y=-(l.cam[1]-l.cam[2]*940/1920/2)*k;im.style.transform=`translate(${x}px,${y}px) scale(${k})`;d.append(im);
  if(l.cover){const c=document.createElement('div');c.className='cover';Object.assign(c.style,{left:l.cover[0]*k+x+'px',top:l.cover[1]*k+y+'px',width:l.cover[2]*k+'px',height:l.cover[3]*k+'px',background:`var(--${l.cover[4]})`});d.append(c);}
  for(const b of l.boxes){const e=document.createElement('div');e.className='o';Object.assign(e.style,{left:b[0]*k+x-10+'px',top:b[1]*k+y-10+'px',width:b[2]*k+20+'px',height:b[3]*k+20+'px',opacity:l.ba});d.append(e);}
  if(l.ptr){const px=l.ptr[0]*k+x,py=l.ptr[1]*k+y;if(l.ring!=null){const r=document.createElement('div');r.id='ring';const q=20+90*l.ring;Object.assign(r.style,{left:px-q+'px',top:py-q+'px',width:2*q+'px',height:2*q+'px',opacity:1-l.ring});d.append(r);}
   const p=document.createElement('div');p.id='ptr';p.innerHTML='<svg viewBox="0 0 24 24" width="44" height="44"><path d="M3 2l15 11h-7l4 8-3 1.5-4-8-5 5z" fill="#fff" stroke="#000" stroke-width="1.4"/></svg>';p.style.left=px-5+'px';p.style.top=py-4+'px';d.append(p);}}
 els.push(d);}
 if(s.tag){const t=document.createElement('div');t.id='tag';t.textContent=s.tag;els.push(t);}view.replaceChildren(...els);$('part').textContent=s.part;$('cap').textContent=s.cap;$('cap').style.opacity=s.ca;
 return [s.cap?$('cap').getClientRects()[0].height:0,...[...document.querySelectorAll('.card')].map(c=>c.scrollHeight-c.clientHeight)];}
</script>"""

ease = lambda u: 0 if u < 0 else 1 if u > 1 else u * u * (3 - 2 * u)
r2 = lambda v: round(v, 2)


def layer(s, t, a):
    """One scene at its own time t."""
    if s.get("card"):
        return dict(card=s["card"], a=r2(a))
    i = max(k for k, b in enumerate(s["beats"]) if b["t"] <= max(t, 0)); b = s["beats"][i]; cam = b["cam"]
    prev = s["beats"][i - 1]["cam"] if i else s.get("from_cam") or (FULL if s["img"] and cam != FULL else cam); u = ease((t - b["t"] - (0 if i else 0.5)) / 1.1)
    cam = [r2(p + (c - p) * u) for p, c in zip(prev, cam)]
    img = s["img"] + s.get("ext", ".png") if s["img"] else at(s["clip"]["frames"], s["clip"]["map"](t)); out = dict(img=f"file://{REC}/{img}", cam=cam, a=r2(a), boxes=b["boxes"], ba=r2(ease((t - b["t"] - 1.5) / 0.4)))
    if s.get("cover"):
        out["cover"] = s["cover"](t)
    if s.get("pointer"):
        p = s["pointer"]; pos = p["path"][0][1:]
        for (ta, xa, ya), (tb, xb, yb) in zip(p["path"], p["path"][1:]):
            if t < ta:
                break
            u = ease((t - ta) / (tb - ta)); pos = (xa + (xb - xa) * u, ya + (yb - ya) * u)
        out["ptr"] = [r2(v) for v in pos]; near_ = [c for c in ((t - k) / 0.7 for k in p.get("clicks") or [p["click"]]) if 0 <= c < 1]
        if near_:
            out["ring"] = r2(near_[-1])
    return out


def state(T):
    k = max(i for i, s in enumerate(SCENES) if s["t"] <= T); s = SCENES[k]; t = T - s["t"]; layers = [layer(s, t, 1)]
    if k and t < 0.45:                                  # cross-fade from the scene before
        q = SCENES[k - 1]; layers = [layer(q, q["dur"] - 0.001, 1), layer(s, t, ease(t / 0.45))]
    b = [b for b in s["beats"] if b["t"] <= t][-1]; tag = s.get("tag") if s.get("tag_from", 0) <= t < s.get("tag_to", 1e9) else None
    return dict(layers=layers, part=s["part"], cap=b["cap"], ca=1 if k and b is s["beats"][0] and b["cap"] == SCENES[k - 1]["beats"][-1]["cap"] else r2(min(ease((t - b["t"]) / 0.3), 1)), tag=tag)


def main():
    story(); T = 0
    for s in SCENES:
        s["t"] = T; T += s["dur"]
    print(f"{T:.1f} s, {len(SCENES)} scenes, {sum(len(s['beats']) for s in SCENES)} captions")
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=str(next((ROOT / "browser").glob("*/chrome-headless-shell"))), args=["--no-sandbox", "--allow-file-access-from-files", "--force-color-profile=srgb"])
        page = b.new_page(viewport={"width": W, "height": H}); f = REC / f"stage{SEG or ''}.html"; f.write_text(PAGE); page.goto(f"file://{f}"); page.evaluate("c => { CARDS = c; }", cards()); worst = 0

        def shot(t, **how):
            nonlocal worst
            hs = page.evaluate("s => draw(s)", state(t)); worst = max(worst, hs[0]); assert hs[0] < 110 and all(v <= 0 for v in hs[1:]), ("does not fit", t, hs); return page.screenshot(**how)
        if STILLS:
            STILLS.mkdir(parents=True, exist_ok=True); i = 0
            for s in SCENES:
                for x in s["beats"]:
                    shot(s["t"] + x["t"] + min(x["d"] - 0.1, 3.5), path=str(STILLS / f"{i:02d}.png")); i += 1
            print("tallest caption", worst); return
        if SEG is None:                                     # check that everything fits, then draw the pieces side by side
            for s in SCENES:
                for x in s["beats"]:
                    shot(s["t"] + x["t"] + 0.6 * x["d"], type="jpeg", quality=30)
            b.close(); began = time.time(); jobs = [subprocess.Popen([sys.executable, *sys.argv], env={**os.environ, "SEG": str(k)}) for k in range(SEGMENTS)]; assert not any([j.wait() for j in jobs])
            lst = OUT.with_suffix(".list"); lst.write_text("".join(f"file '{OUT.with_suffix(f'.{k}.mp4')}'\n" for k in range(SEGMENTS)))
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", "-map_metadata", "-1", "-fflags", "+bitexact", str(OUT)], check=True)
            print(f"drawn in {time.time() - began:.0f} s, tallest caption {worst}")
        else:
            total = round(T * FPS); cut = [total * k // SEGMENTS for k in range(SEGMENTS + 1)]; out = OUT.with_suffix(f".{SEG}.mp4")
            ff = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-", "-an", "-c:v", "libx264", "-threads", "3", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                                   "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-g", "60", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact", str(out)], stdin=subprocess.PIPE)
            last = jpg = None
            for i in range(cut[int(SEG)], cut[int(SEG) + 1]):
                key = json.dumps(state(i / FPS), sort_keys=True)
                if key != last:
                    jpg, last = shot(i / FPS, type="jpeg", quality=95), key
                ff.stdin.write(jpg)
            ff.stdin.close(); assert ff.wait() == 0; return
    lines, last = ["What the captions say, with the time each one appears.", ""], None
    for s in SCENES:
        if s["part"] and s["part"] != last:
            last = s["part"]; lines += ["", last.upper()]
        for x in s["beats"]:
            t = int(s["t"] + x["t"]); lines.append(f"{t // 60}:{t % 60:02d}  {x['cap'] or '(card)'}")
        if s.get("card"):
            text = re.sub(r"</(td|th|li|p|h1|span|small|b|i)>", " ", cards()[s["card"]].replace("</tr>", "\n").replace("</li>", "\n").replace("</p>", "\n").replace("</h1>", "\n").replace("<br>", " ").replace("</div>", "\n")); lines += ["      " + re.sub(r"\s+", " ", re.sub("<[^>]+>", "", v)).replace("&copy;", "©").replace("&#8211;", "–").strip() for v in text.split("\n") if v.strip()]
    OUT.with_name("transcript.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


main()
