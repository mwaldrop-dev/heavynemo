"""Offline test of the turn-taking with a pretend HeavyDB: no server, no GPU."""
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "demo"), str(HERE.parent)]
import engine                                            # noqa: E402


class Pretend:
    """Lists `busy` as running until `stubborn` cancels have arrived."""

    def __init__(self, session, busy=(), stubborn=2):
        self.session, self.busy, self.left, self.cancelled = session, list(busy), stubborn, []
        self.client = self

    def get_queries_info(self, _):
        return [SimpleNamespace(db_name="imagery", query_session_id=s) for s in self.busy]

    def interrupt(self, session, _):
        self.cancelled.append(session)
        self.left -= 1
        if self.left == 0:
            self.busy.remove(session)


if len(sys.argv) > 1:                                    # the other process: take the turn and hold it
    engine.TURN = sys.argv[1]
    with engine.my_turn(Pretend("other-session")):
        print("holding", flush=True)
        time.sleep(float(sys.argv[2]))
    raise SystemExit

engine.TURN = os.path.join(tempfile.mkdtemp(), "turn.lock")


def other(seconds):
    p = subprocess.Popen([sys.executable, __file__, engine.TURN, str(seconds)], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline() == "holding\n"
    return p


p = other(1.0)
t = time.monotonic()
with engine.my_turn(Pretend("me")):
    waited = time.monotonic() - t
    assert 0.7 < waited < 3, waited
    assert Path(engine.TURN).read_text() == "me" and os.stat(engine.TURN).st_mode & 0o777 == 0o600
assert Path(engine.TURN).read_text() == ""
print(f"waits for the other program: {waited:.1f} s")

p = other(60)
p.send_signal(signal.SIGKILL)
p.wait()
h = Pretend("me", busy=["other-session"], stubborn=3)
with engine.my_turn(h):
    assert h.cancelled == ["other-session"] * 3 and not h.busy
print("after a killed program: cancels its query and waits until it is gone")

h = Pretend("me", busy=["someone-else"])
engine.WAIT = 1
try:
    with engine.my_turn(h):
        raise SystemExit("ran beside another query")
except RuntimeError as e:
    assert not h.cancelled
    print("never cancels a query that is not ours:", e)
p = other(3)
try:
    with engine.my_turn(Pretend("me")):
        raise SystemExit("two turns at once")
except RuntimeError as e:
    print("gives up in the end:", e)
p.wait()
