"""Make the read-only HeavyDB login the agent tools use. Run once, with the server on port 6294 running.

The login may only SELECT from the tables below. Its random password is kept in PASSFILE, readable by root in WSL only.
Running this again gives the login a new password. Nothing in heavyai is touched: reading its buildings table would need access
to that whole database, so the login uses demo_buildings, the copy in imagery that covers the scene.
"""
import json
import os
import secrets
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tiles import connect, rows                          # noqa: E402

USER = "imagery_reader"
PASSFILE = Path("/opt/geonemo-search/agent/reader.json")
TABLES = ["demo_tiles", "demo_tile_cells", "demo_buildings", "demo_use_cases", "demo_known", "image_tiles"]

if __name__ == "__main__":
    pw = secrets.token_hex(24)
    PASSFILE.parent.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(PASSFILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"user": USER, "password": pw}, f)
    db = connect("imagery")
    have = [u for u in db.client.get_users(db.session)]
    if USER in have:
        db.sql(f"ALTER USER {USER} (password = '{pw}', is_super = 'false')")
    else:
        db.sql(f"CREATE USER {USER} (password = '{pw}', is_super = 'false', default_db = 'imagery')")
    db.sql(f"GRANT ACCESS ON DATABASE imagery TO {USER}")
    for t in TABLES:
        db.sql(f"GRANT SELECT ON TABLE {t} TO {USER}")
    db.close()
    print(f"login {USER} is ready; its password is in {PASSFILE} (WSL, root only)")
