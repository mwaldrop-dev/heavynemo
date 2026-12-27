"""Record the real demo page in a clean headless browser: sharp stills, and live clips as timed frames.

Usage: record.py OUT questions         the planners' questions: live clips, the review list, two steps of "How it works"
       record.py OUT search            the click, the results and "How it works" (quick searches only)
       record.py OUT outline           all of the third video but the speed test
       record.py OUT views             "Pick your parts" and "Data sources"
       record.py OUT speed TASK SIZE   one speed test, e.g. speed 0 0 (10 m, 100,000) or speed 0 3 (10 m, 9.6 million)
Only the page is recorded. Nothing is drawn into it: pointer, callouts and captions are added later by build.py.
"""
import base64
import json
import os
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path("/opt/demo-video")
URL = "http://127.0.0.1:" + os.environ.get("DEMO_PORT", "8770") + "/"
W, H = 1366, 669                                        # shown in the video at 1920 x 940, above the caption band
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
FONTS = ROOT / "fonts.conf"
(ROOT / "fonts").mkdir(exist_ok=True)                  # only the page's own two fonts, so that nothing else is picked
for f in ("segoeui", "segoeuib", "segoeuisl", "seguisb", "segoeuil", "segoeuii", "consola", "consolab"):
    link = ROOT / "fonts" / f"{f}.ttf"
    if not link.is_symlink() and Path(f"/mnt/c/Windows/Fonts/{f}.ttf").exists():
        link.symlink_to(f"/mnt/c/Windows/Fonts/{f}.ttf")
FONTS.write_text("""<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>/opt/demo-video/fonts</dir><cachedir>/opt/demo-video/tmp/fc3</cachedir>
<match target="pattern"><test name="family"><string>monospace</string></test><edit name="family" mode="prepend" binding="strong"><string>Consolas</string></edit></match>
<match target="pattern"><test name="family"><string>system-ui</string></test><edit name="family" mode="prepend" binding="strong"><string>Segoe UI</string></edit></match><match target="pattern"><test name="family"><string>sans-serif</string></test><edit name="family" mode="prepend" binding="strong"><string>Segoe UI</string></edit></match><match target="pattern"><test name="family"><string>sans</string></test><edit name="family" mode="prepend" binding="strong"><string>Segoe UI</string></edit></match>
<match target="pattern"><edit name="family" mode="append_last"><string>Segoe UI</string></edit></match></fontconfig>""")
os.environ["FONTCONFIG_FILE"] = str(FONTS)

BOXES = """sel => Object.fromEntries(Object.entries(sel).map(([k, s]) => { const e = [...document.querySelectorAll(s)].at(0); if (!e) return [k, null];
  const r = e.getBoundingClientRect(); return [k, [r.x, r.y, r.width, r.height].map(v => Math.round(v * 10) / 10)]; }))"""


def until(page, test, limit=60):
    """Wait for something on the page. Asked from outside, because the page's security policy forbids eval."""
    end = time.time() + limit
    while not page.evaluate(test):
        assert time.time() < end, test
        page.wait_for_timeout(50)


LISTS = """() => Object.fromEntries(Object.entries({ rows: '#hbody tr', funnel: '#hbody .funnel > div', facts_: '#hbody .facts > div', chip: '#chips .chip', tally: '.tally li', paras: '#hbody details p' }).map(([k, s]) => [k, [...document.querySelectorAll(s)].map(e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height].map(v => Math.round(v * 10) / 10); })]))"""


class Clip:
    """Frames of the page with their times, as the browser paints them."""
    def __init__(self, page, name):
        self.dir = OUT / name; self.dir.mkdir(exist_ok=True); self.frames, self.t0 = [], None
        for f in self.dir.glob("*.jpg"):
            f.unlink()
        self.cdp = page.context.new_cdp_session(page); self.cdp.on("Page.screencastFrame", self._got)
        self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 95, "everyNthFrame": 1})

    def _got(self, e):
        self.cdp.send("Page.screencastFrameAck", {"sessionId": e["sessionId"]})
        n = f"{len(self.frames):05d}.jpg"; (self.dir / n).write_bytes(base64.b64decode(e["data"])); self.frames.append([n, e["metadata"]["timestamp"]])

    def stop(self, **more):
        self.cdp.send("Page.stopScreencast"); self.cdp.detach()
        (self.dir / "clip.json").write_text(json.dumps({"frames": self.frames, **more}, indent=1))
        print(self.dir.name, len(self.frames), "frames")


def browser(p, scale, **more):
    exe = next((ROOT / "browser").glob("*/chrome-headless-shell"))
    b = p.chromium.launch(executable_path=str(exe), args=["--no-sandbox", "--hide-scrollbars", "--force-color-profile=srgb"])
    page = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=scale, color_scheme="dark", locale="en-US", **more).new_page()
    page.goto(URL); page.wait_for_selector("#examples button"); page.wait_for_timeout(1200)
    return b, page


def search(p):
    shots = {}

    def still(name, **sel):
        page.wait_for_timeout(500); page.screenshot(path=str(OUT / f"{name}.png")); shots[name] = page.evaluate(BOXES, sel); shots[name].update(page.evaluate(LISTS)); print("still", name)

    # 1. The live click, at the size of the video
    b, page = browser(p, 1920 / W)
    ex = page.evaluate("async () => (await (await fetch('/start')).json()).examples[0]")
    clip = Clip(page, "click"); page.wait_for_timeout(800)
    at = page.evaluate("""async tile => { const g = (await (await fetch('/search?tile=' + tile)).json()).chosen, k = V / S * z; return [x + (g.col + 64) * k, y + (g.row + 64) * k]; }""", ex["tile"])
    page.wait_for_timeout(600); t = time.time(); page.mouse.click(*at); until(page, "!!(last && last.matches)"); done = time.time(); page.wait_for_timeout(1500)
    clip.stop(clicked=t, answered=done, at=at); b.close()

    # 2. Sharp stills of one click; every number in the video comes from this one
    b, page = browser(p, 2.8)
    still("start", map="#map")
    page.mouse.click(*at); until(page, "!!(last && last.matches)"); page.wait_for_timeout(1500)
    data = page.evaluate("last"); assert data["chosen"]["tile"] == ex["tile"], "the click picked another square"
    page.evaluate("document.querySelector('aside').scrollTop += document.querySelector('#result').getBoundingClientRect().top - 12")
    still("result", chosen="#chosen", n1=".nums div:nth-child(1)", n2=".nums div:nth-child(2)", map="#map")
    page.evaluate("document.querySelector('#chips').scrollIntoView({block:'start'}); document.querySelector('aside').scrollTop -= 50")
    still("chips", chips="#chips", first="#chips button", warn="#chips + p")
    page.evaluate("document.querySelector('aside').scrollTop = 0"); page.click("#hopen"); page.wait_for_timeout(1000)
    sel = dict(title="#hbody h2", chips="#hbody .who", text="#hbody > p", pic="#hbody .pic", facts="#hbody .facts", bar="#hbody .bar", table="#hbody table")
    titles = page.evaluate("[...document.querySelectorAll('#hsteps button')].map(b => b.getAttribute('aria-label'))"); texts = {}
    for n in range(1, len(titles) + 1):
        page.click(f"#hsteps button[aria-label^='Step {n}:']")
        until(page, "!document.querySelector('#hbody').innerText.includes('Fetching') && !!document.querySelector('#hbody details')"); page.wait_for_timeout(1200)
        until(page, "(() => { const d = document.querySelector('#dots'); return d.hidden || (d.complete && d.naturalWidth); })()")
        still(f"step{n:02d}", **sel); texts[f"step{n:02d}"] = page.evaluate("[...document.querySelectorAll('#hbody tr, #hbody .facts > div')].map(e => e.innerText)")
        page.evaluate("document.querySelector('#hbody details').open = true"); page.wait_for_timeout(300)
        page.evaluate("(document.querySelector('#hbody details pre') || document.querySelector('#hbody details')).scrollIntoView({block:'start'}); document.querySelector('#hbody').scrollTop -= 60")
        still(f"step{n:02d}-details", pre="#hbody details pre", details="#hbody details")
        page.evaluate("document.querySelector('#hbody details').open = false")
    why = page.evaluate("""async click => { const o = {}; for (const k of ['zones', 'buildings', 'scores']) { const j = await (await fetch(`/why/${k}?click=${click}`)).json(); delete j.grid; delete j.shapes; delete j.walked; o[k] = j; } o.about = await (await fetch('/about')).json(); return o; }""", data["click"])
    (OUT / "data.json").write_text(json.dumps({"click": data, "why": why, "boxes": shots, "titles": titles, "texts": texts, "recorded": time.strftime("%Y-%m-%d %H:%M")}, indent=1))
    b.close()


def questions(p):
    """The planners' questions. Each live clip keeps the time and place of every click, so that build.py can draw the pointer."""
    shots, asked, names = {}, [], ["Quarries", "Industrial areas", "Farmland", "Golf courses"]
    panel = "document.querySelector('aside')"
    mid = lambda page, sel: page.evaluate("s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }", sel)
    button = lambda k: f"#caselist button:nth-of-type({k + 1})"

    def press(page, clip, sel, events, what):
        at = mid(page, sel); events.append([time.time(), *at, what]); page.mouse.click(*at)

    def answered(page, k):
        until(page, f"!!(last && last.case && last.case.name === {json.dumps(names[k])})")

    # 1. The first question, from the start page
    b, page = browser(p, 1920 / W); ev = []
    clip = Clip(page, "ask"); page.wait_for_timeout(1500); press(page, clip, button(0), ev, "Quarries"); page.mouse.move(5, 5); answered(page, 0); page.wait_for_timeout(2500)
    clip.stop(events=ev); b.close()

    # 2. Through the list: two places, then those that are not on the map
    b, page = browser(p, 2); ev = []
    page.click(button(0)); answered(page, 0); page.wait_for_timeout(1500)
    page.evaluate(panel + ".scrollTop += document.querySelector('#cfilter').getBoundingClientRect().top - 60"); page.wait_for_timeout(500)
    boxes = page.evaluate(BOXES, dict(filter="#cfilter", view="#cview", one="#cone"))
    clip = Clip(page, "walk"); page.wait_for_timeout(2000)
    for sel, what, wait in (("#cnext", "2", 2600), ("#cnext", "3", 2900), ("#cfilter button[data-f=none]", "not on the map", 2200), ("#cnext", "15", 1500), ("#cnext", "17", 9000)):
        press(page, clip, sel, ev, what); page.wait_for_timeout(wait)
    place = page.evaluate("document.querySelector('#cone').innerText"); assert "Place 17 of 25" in place and "Not on this map: check" in place, place
    boxes.update(page.evaluate(BOXES, dict(last="#cone")))
    clip.stop(events=ev, boxes=boxes, place=place); b.close()

    # 3. The other three questions
    b, page = browser(p, 1920 / W); ev = []
    page.click(button(0)); answered(page, 0); page.wait_for_timeout(1000); page.evaluate(panel + ".scrollTop = 120"); page.wait_for_timeout(500)
    clip = Clip(page, "others"); page.wait_for_timeout(1500)
    for k in (1, 2, 3):
        press(page, clip, button(k), ev, names[k]); page.mouse.move(5, 5); answered(page, k); page.evaluate(panel + ".scrollTop = 120"); page.wait_for_timeout(3600)
    clip.stop(events=ev); b.close()

    # 4. Sharp stills, and the answers all captions count from
    b, page = browser(p, 2.8)

    def still(name, **sel):
        page.wait_for_timeout(500); page.screenshot(path=str(OUT / f"{name}.png")); shots[name] = page.evaluate(BOXES, sel); shots[name].update(page.evaluate(LISTS)); print("still", name)
    for k in (3, 2, 1, 0):
        page.evaluate(panel + ".scrollTop = 0"); page.click(button(k)); answered(page, k); page.wait_for_timeout(1200); asked.insert(0, page.evaluate("last"))
        page.evaluate(panel + ".scrollTop += document.querySelector('#cresult').getBoundingClientRect().top - 12")
        still(f"case{k}", tally=".tally", filter="#cfilter", view="#cview", head="#cresult h2", text="#cresult > p:nth-of-type(2)")
    page.evaluate("document.querySelector('#clist').scrollIntoView({block:'start'})"); page.evaluate(panel + ".scrollTop -= 20"); still("case0-list", list="#clist", save="#csave")
    page.evaluate("document.querySelector('.worth').nextElementSibling.open = true"); page.evaluate(panel + ".scrollTop += document.querySelector('.worth').nextElementSibling.getBoundingClientRect().top - 120"); still("case0-not", misses=".worth + details")
    page.evaluate(panel + ".scrollTop = 0"); page.click("#hopen"); page.wait_for_timeout(1000)
    for name, title in (("q-ten", "Ten examples make one question"), ("q-map", "The answer is compared with a public map")):
        page.click(f"#hsteps button[aria-label$='{title}']"); until(page, "!!document.querySelector('#hbody details')"); page.wait_for_timeout(1500)
        still(name, title="#hbody h2", text="#hbody > p", pic="#hbody .pic", facts="#hbody .facts", ten="#hbody .ten")
    (OUT / "questions.json").write_text(json.dumps({"asked": asked, "about": page.evaluate("async () => (await fetch('/about')).json()"), "boxes": shots}, indent=1)); b.close()


def views(p):
    shots = {}
    b, page = browser(p, 2.8)

    def still(name, **sel):
        page.wait_for_timeout(500); page.screenshot(path=str(OUT / f"{name}.png")); shots[name] = page.evaluate(BOXES, sel); print("still", name)
    top = lambda box, el: page.evaluate("([b, e]) => { const x = document.querySelector(b), y = typeof e === 'string' ? document.querySelector(e) : document.querySelectorAll(e[0])[e[1]]; x.scrollTop += y.getBoundingClientRect().top - x.getBoundingClientRect().top - 8; }", [box, el])
    still("lead", lead="#lead", cases="#caselist")
    page.click("#popen"); still("parts", title="#pbody h2", limits="#pbody .limits", geometry="#pbody .part")
    top("#pbody", ["#pbody .part", 1]); still("parts-used", raster="#pbody .part:nth-of-type(2)", pipeline="#pbody .part:nth-of-type(4)", clay="#pbody .part:nth-of-type(5)")
    top("#pbody", ["#pbody h3", 1]); still("parts-db", brought="#pbody .parts:nth-of-type(2)", velox="#velox")
    page.evaluate("document.querySelector('#pbody').scrollTop = 1e6"); still("parts-end", left="#pbody ul", brought="#pbody .parts:nth-of-type(2)", velox="#velox", own="#pbody .parts:nth-of-type(3)")
    page.click("#pclose"); page.click("#dopen"); page.wait_for_selector("#dbody .src"); still("sources", title="#dbody h2", first="#dbody .src")
    top("#dbody", ["#dbody .src", 1]); still("sources-buildings", building="#dbody .src:nth-of-type(2)", rows="#dbody .src:nth-of-type(2) dl dd:nth-of-type(8)")
    (OUT / "views.json").write_text(json.dumps({"boxes": shots, "sources": page.evaluate("async () => (await fetch('/sources')).json()"), "parts": page.inner_text("#pbody") if page.is_visible("#pbody") else page.evaluate("document.querySelector('#pbody').textContent")}, indent=1)); b.close()


HIDE = """box => { const b = document.querySelector(box).getBoundingClientRect(); for (const e of document.querySelectorAll(box + ' > *, ' + box + ' .part, ' + box + ' .src > h3, ' + box + ' .src dt, ' + box + ' .src dd')) {
  const r = e.getBoundingClientRect(); if (e.querySelector('.part, dl')  && !e.classList.contains('part')) continue; e.style.visibility = r.top < b.top - 1 || r.bottom > b.bottom + 1 ? 'hidden' : ''; } }"""


def outline(p):
    """Everything the third video needs, except the speed test: the quarry question live, the places, four steps, the parts, the data sources."""
    shots = {}; panel = "document.querySelector('aside')"; q = "#caselist button:nth-of-type(1)"
    mid = lambda page, sel: page.evaluate("s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }", sel)
    answered = lambda page: until(page, "!!(last && last.case)")

    # 1. The question, live, from the start page
    b, page = browser(p, 1920 / W); clip = Clip(page, "ask"); page.wait_for_timeout(1500); at = mid(page, q); boxes = page.evaluate(BOXES, dict(button=q))
    t = time.time(); page.mouse.click(*at); page.mouse.move(5, 5); answered(page); done = time.time(); page.wait_for_timeout(2500); live = page.evaluate("last")
    boxes.update(page.evaluate(BOXES, dict(tally=".tally", nums="#cresult .nums", head="#cresult h2")))
    clip.stop(events=[[t, *at, "Quarries"]], answered=done, boxes=boxes, answer=live); b.close()

    # 2. Through the first places
    b, page = browser(p, 1920 / W); ev = []; page.click(q); answered(page); page.wait_for_timeout(1500)
    page.evaluate("document.querySelectorAll('#cresult > h2:first-child, #cresult > p.soft').forEach(e => { e.style.visibility = 'hidden'; })")   # they would be cut at the top edge
    page.evaluate(panel + ".scrollTop += document.querySelector('#cview').getBoundingClientRect().bottom - innerHeight + 14"); page.wait_for_timeout(500)
    boxes = page.evaluate(BOXES, dict(view="#cview", nums="#cresult .nums", text="#cresult > p:nth-of-type(2)")); clip = Clip(page, "walk"); page.wait_for_timeout(4000); places = [page.inner_text("#cone")]
    for _ in range(2):
        at = mid(page, "#cnext"); ev.append([time.time(), *at, "next"]); page.mouse.click(*at); page.wait_for_timeout(4500); places.append(page.inner_text("#cone"))
    clip.stop(events=ev, boxes=boxes, places=places); b.close()

    # 3. Sharp stills
    b, page = browser(p, 2.8)

    def still(name, **sel):
        page.wait_for_timeout(500); page.screenshot(path=str(OUT / f"{name}.png")); shots[name] = page.evaluate(BOXES, sel); print("still", name)
    page.click(q); answered(page); page.wait_for_timeout(1500); data = page.evaluate("last"); page.click("#hopen"); page.wait_for_timeout(1000); texts = {}
    for name, title in (("how-clay", "Clay describes each square in 1,024 numbers"), ("how-rank", "HeavyDB compares it with every square"), ("how-near", "cuGeo finds the buildings in those areas"), ("how-map", "The answer is compared with a public map"), ("how-time", "Where the time went")):
        page.click(f"#hsteps button[aria-label$='{title}']"); until(page, "!document.querySelector('#hbody').innerText.includes('Fetching') && !!document.querySelector('#hbody details')"); page.wait_for_timeout(1200)
        until(page, "(() => { const d = document.querySelector('#dots'); return d.hidden || (d.complete && d.naturalWidth); })()")
        page.evaluate(HIDE, "#hbody"); still(name, title="#hbody h2", text="#hbody > p", pic="#hbody .pic", facts="#hbody .facts", map="#map"); texts[name] = page.inner_text("#hbody")
    why = page.evaluate("async c => { const j = await (await fetch('/why/buildings?click=' + c)).json(); return j.cugeo; }", data["click"])
    page.click("#hclose"); page.click("#popen"); page.wait_for_timeout(500)
    top = lambda box, el, n=0: page.evaluate("([b, e, n]) => { const x = document.querySelector(b), y = document.querySelectorAll(e)[n]; x.scrollTop += y.getBoundingClientRect().top - x.getBoundingClientRect().top - 12; }", [box, el, n])
    part = lambda n: f"#pbody .parts:nth-of-type({n[0]}) .part:nth-of-type({n[1]})"
    # The first block has the times of earlier runs, which differ from the run in this video, so the top is shown without the list and the list from the second block on.
    page.evaluate("document.querySelectorAll('#pbody .limits ~ *').forEach(e => { e.style.visibility = 'hidden'; })"); still("parts", title="#pbody h2", limits="#pbody .limits")
    page.evaluate("document.querySelectorAll('#pbody .limits ~ *').forEach(e => { e.style.visibility = ''; })")
    top("#pbody", "#pbody .part", 1); page.evaluate(HIDE, "#pbody"); still("parts-tools", a=part((1, 2)), b=part((1, 3)), c=part((1, 4)), d=part((1, 5)))
    top("#pbody", "#pbody .part", 3); page.evaluate(HIDE, "#pbody"); still("parts-db", a=part((2, 1)))
    page.click("#pclose"); page.click("#dopen"); page.wait_for_selector("#dbody .src")
    for name, n in (("data-image", 0), ("data-buildings", 1), ("data-land", 2)):
        top("#dbody", "#dbody .src h3", n); page.evaluate(HIDE, "#dbody"); shots[name + "-rows"] = page.evaluate("n => [...document.querySelectorAll('#dbody .src')[n].querySelectorAll('h3, dt, dd')].map(e => { const r = e.getBoundingClientRect(); return [e.innerText, r.x, r.y, r.width, r.height]; })", n); still(name, h="#dbody .src h3")
    (OUT / "outline.json").write_text(json.dumps({"answer": data, "cugeo": why, "about": page.evaluate("async () => (await fetch('/about')).json()"), "boxes": shots, "texts": texts, "recorded": time.strftime("%Y-%m-%d %H:%M")}, indent=1)); b.close()


def cores(pid, stop, out):
    """How many processor threads HeavyDB kept busy, sampled four times a second."""
    tick, last = os.sysconf("SC_CLK_TCK"), None
    while not stop.is_set():
        f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split(); now = (time.time(), (int(f[11]) + int(f[12])) / tick)
        if last:
            out.append([round(now[0], 3), round((now[1] - last[1]) / (now[0] - last[0]), 2)])
        last = now; stop.wait(0.25)


def speed(p, task, size):
    # Long runs: the page's clock ticks once a second (its reduced motion setting), so that drawing it costs almost no processor time.
    b, page = browser(p, 1920 / W, reduced_motion="reduce" if size > 1 else "no-preference")
    page.click("#sopen"); page.wait_for_selector("#ssize button"); page.click(f"#stask button:nth-of-type({task + 1})"); page.click(f"#ssize button:nth-of-type({size + 1})"); page.wait_for_timeout(500)
    pid = int(os.popen("pgrep -x heavydb | head -1").read()); stop, load = threading.Event(), []
    threading.Thread(target=cores, args=(pid, stop, load), daemon=True).start()
    clip = Clip(page, f"speed-{task}-{size}"); page.wait_for_timeout(700); t = time.time(); phases, seen = [], None
    boxes = page.evaluate(BOXES, dict(run="#srun", cugeo="#s-cugeo", plain="#s-plain", task="#stask", size="#ssize", wait="#swait")); page.click("#srun")
    while time.time() - t < 400:
        s = page.evaluate("async () => (await fetch('/speed/state')).json()")
        if s.get("phase") != seen:
            seen = s.get("phase"); phases.append([time.time(), seen])
        if not s["running"]:
            break
        page.wait_for_timeout(100 if size < 2 else 500)
    page.wait_for_timeout(2500); stop.set(); boxes.update(page.evaluate(BOXES, dict(result="#sresult", shapes="#shapes")))
    clip.stop(clicked=t, phases=phases, state=s, choices={k: v for k, v in page.evaluate("async () => (await fetch('/speed/choices')).json()").items() if k in ("threads", "cap_gb", "earlier")}, load=load, boxes=boxes)
    page.screenshot(path=str(OUT / f"speed-{task}-{size}.png")); b.close(); print(s)


with sync_playwright() as p:
    {"search": search, "questions": questions, "views": views, "outline": outline}[sys.argv[2]](p) if sys.argv[2] != "speed" else speed(p, int(sys.argv[3]), int(sys.argv[4]))
