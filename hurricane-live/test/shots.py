"""Use the page as a viewer would, in a headless browser, and save screenshots. shots.py FOLDER TOWN [standin]
A run at 1440 px with a reload in the middle and a second window that tries to start another run; then the finished page at 1440 and 390 px, light and dark."""
import sys, time, os; from pathlib import Path; from playwright.sync_api import sync_playwright
out, town, stand = Path(sys.argv[1]), sys.argv[2], "standin" in sys.argv; out.mkdir(parents=True, exist_ok=True); U = "http://127.0.0.1:8780"; bad = []
exe = str(next(Path("/opt/demo-video/browser").glob("*/chrome-headless-shell")))
text = lambda p, q: p.locator(q).inner_text()
with sync_playwright() as w:
    b = w.chromium.launch(executable_path=exe, args=["--no-sandbox"])
    def page(width, height, scheme):
        p = b.new_context(viewport=dict(width=width, height=height), color_scheme=scheme, device_scale_factor=2 if width < 500 else 1).new_page()
        p.on("pageerror", lambda e: bad.append(f"page error: {e}")); p.on("console", lambda m: bad.append("console: " + m.text) if m.type == "error" else None); p.goto(U, wait_until="load"); p.wait_for_selector("#towns button"); p.wait_for_timeout(400); return p
    wide = lambda p: p.evaluate("document.documentElement.scrollWidth - innerWidth")
    p = page(1440, 900, "light"); p.locator("#towns button", has_text=town).click(); p.wait_for_timeout(700); p.screenshot(path=out / "1-ready-1440-light.png")
    p.click("#go"); p.wait_for_function("document.querySelectorAll('#svg .no, #svg .gone').length > 60" if town != "Dekle Beach" else "true"); p.screenshot(path=out / "2-running-1440-light.png")
    before = text(p, "#s1 b"); p.reload(); p.wait_for_function("/^[1-9]/.test(document.querySelector('#s1 b').textContent)"); print("scored before the reload:", before, "| after it:", text(p, "#s1 b"), "| filed", text(p, "#s2 b"))
    q = page(1440, 900, "dark"); q.wait_for_timeout(300); print("second window during the run:", text(q, "#go"), "| disabled:", q.locator("#go").is_disabled()); r = q.evaluate("fetch('/api/start',{method:'POST',headers:{'Content-Type':'application/json'},body:'{\"town\":\"keaton\"}'}).then(async r=>[r.status,(await r.json()).error])"); print("its own Start:", r); bad[:] = [x for x in bad if "409" not in x]
    if stand or p.evaluate("fetch('/api/status').then(r=>r.json()).then(d=>d.claude)"): p.wait_for_function("(document.querySelector('#checks').textContent.match(/\u201c/g)||[]).length > 2", timeout=200000); p.screenshot(path=out / "3-checking-1440-light.png", full_page=True)
    p.wait_for_function("/^Finished/.test(document.querySelector('#say').textContent)", timeout=400000); print(text(p, "#say"))
    for s in ("#s1", "#s2", "#s3", "#s4"): print(" ", " | ".join(text(p, s).split("\n")[:3]))
    p.locator("#checks button").first.click(); p.wait_for_selector("#log code", state="attached"); p.wait_for_timeout(600); p.screenshot(path=out / "4-building-1440-light.png"); print("history:", text(p, "#log").replace("\n", " / ")[:600])
    p.screenshot(path=out / "5-finished-1440-light.png", full_page=True); print("sideways overflow 1440:", wide(p))
    q.wait_for_function("/^Finished/.test(document.querySelector('#say').textContent)", timeout=400000); q.wait_for_timeout(500); q.screenshot(path=out / "5-finished-1440-dark.png", full_page=True)
    for s in ("light", "dark"):
        m = page(390, 844, s); m.wait_for_function("/^Finished/.test(document.querySelector('#say').textContent)"); m.wait_for_timeout(900); print("sideways overflow 390:", wide(m)); m.screenshot(path=out / f"6-finished-390-{s}.png", full_page=True)
    b.close()
print("problems:", bad or "none")
