"""The page and two agent programs, all asking at once: HeavyDB must never work on two of their queries together.

Then: a timed-out query is really gone from HeavyDB, and so is the query of a program that was killed.
HeavyDB on 6294 and the page on 8770 must be running. Run it through test-all.sh, which guards the GPU memory.
"""
import asyncio
import json
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from mcp import ClientSession, StdioServerParameters     # noqa: E402
from mcp.client.stdio import stdio_client                # noqa: E402

from tiles import connect                                # noqa: E402

SLOW = "SELECT COUNT(*) FROM demo_buildings a JOIN demo_buildings b ON a.cell = b.cell WHERE ST_Distance(a.g, b.g) < 1"
me = StdioServerParameters(command=sys.executable, args=[str(HERE / "agent_server.py")])
bad, seen, stop = [], [], threading.Event()


def ok(name, good, note=""):
    print(f"{'ok   ' if good else 'WRONG'} {name} {note}", flush=True)
    if not good:
        bad.append(name)


def watch():
    h = connect("imagery")
    while not stop.is_set():
        seen.append([(q.login_name, q.exec_device_type, q.query_str) for q in h.client.get_queries_info(h.session)
                     if q.query_session_id != h.session and q.db_name == "imagery"])
        time.sleep(0.02)


async def agent(calls):
    out = []
    async with stdio_client(me) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        for tool, a in calls:
            x = await s.call_tool(tool, a)
            out.append((x.is_error, "".join(c.text for c in x.content)))
    return out


def page(tile):
    return json.load(urllib.request.urlopen(f"http://127.0.0.1:8770/search?tile={tile}", timeout=90))["nearby"]["buildings"]


async def main():
    threading.Thread(target=watch, daemon=True).start()
    far = {"tile_id": 23368, "metres": 2000}
    a, b, *p = await asyncio.gather(
        agent([("run_query", {"sql": SLOW}), ("count_buildings_near_lookalikes", far)]), agent([("count_buildings_near_lookalikes", far)] * 3),
        *(asyncio.to_thread(page, t) for t in (25464, 25137, 23368, 25970)))
    n = [json.loads(x[1])["buildings_inside_or_within_distance"]["buildings"] for x in [a[1], *b]]
    ok("right answers under load", n == [388274] * 4 and p == [83980, 55041, 130141, 89902], str((n, p)))
    ok("the slow query was stopped", a[0][0] and "Stopped" in a[0][1])
    most = max(len(x) for x in seen)
    ok("never two queries at once", most == 1, f"most seen together {most}, in {len(seen)} looks")
    kinds = {(who, dev) for x in seen for who, dev, q in x if "ST_Distance(a.g" in q}
    ok("the free-form query ran on the CPU", kinds == {("imagery_reader", "CPU")}, str(kinds))

    # A program killed in the middle of a query.
    q = subprocess.Popen([me.command, *me.args], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    for m in ({"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
              {"method": "notifications/initialized"}, {"id": 2, "method": "tools/call", "params": {"name": "run_query", "arguments": {"sql": SLOW}}}):
        q.stdin.write(json.dumps({"jsonrpc": "2.0", **m}) + "\n")
        q.stdin.flush()
        if "id" in m and m["id"] == 1:
            q.stdout.readline()
    end = time.time() + 10
    while not any("ST_Distance(a.g" in x[2] for x in seen[-1]) and time.time() < end:
        time.sleep(0.05)
    started = bool(seen[-1])
    q.kill()
    q.wait()
    time.sleep(1)
    ok("HeavyDB goes on after the program is killed", started and bool(seen[-1]), "(so the next one has to cancel it)")
    at, t = len(seen), time.time()
    got = page(25464)
    after = max(len(x) for x in seen[at:])
    ok("the next search cancels it first", got == 83980 and after == 1 and not any("ST_Distance(a.g" in x[2] for x in seen[-1]), f"{time.time() - t:.1f} s, most together {after}")
    stop.set()


asyncio.run(main())
print("wrong:", bad or "none")
raise SystemExit(bool(bad))
