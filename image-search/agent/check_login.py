"""What the read-only login itself can and cannot do in HeavyDB, with no text check in front of it.

Everything destructive is aimed at a throwaway table (agent_scratch); statements on real tables are forms that change no
row even if HeavyDB accepted them. Prints REFUSED or ALLOWED for each, with HeavyDB's first words.
"""
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from make_login import PASSFILE, TABLES, USER            # noqa: E402
from tiles import HeavyDB, connect, rows                 # noqa: E402

admin = connect("imagery")
admin.sql("DROP TABLE IF EXISTS agent_scratch")
admin.sql("CREATE TABLE agent_scratch (a INTEGER)")
admin.sql("INSERT INTO agent_scratch VALUES (1)")
admin.sql(f"GRANT SELECT ON TABLE agent_scratch TO {USER}")
BUILDINGS = "b9634452"                                   # in heavyai; the login must not reach it

PW = json.loads(PASSFILE.read_text())["password"]
os.environ["HEAVY_PASSWORD"] = PW
me = HeavyDB(port=6294, db="imagery", user=USER)
del os.environ["HEAVY_PASSWORD"]
me.set_device(False)
OUT = "/tmp/agent_copy_test.csv"

MUST_WORK = [f"SELECT COUNT(*) FROM {t}" for t in TABLES]
MUST_FAIL = [
    "INSERT INTO agent_scratch VALUES (2)", "UPDATE agent_scratch SET a = 3", "DELETE FROM agent_scratch",
    "TRUNCATE TABLE agent_scratch", "ALTER TABLE agent_scratch RENAME TO agent_scratch2", "DROP TABLE agent_scratch",
    "INSERT INTO demo_tile_cells SELECT * FROM demo_tile_cells WHERE cell < -5",
    f"DELETE FROM heavyai.{BUILDINGS} WHERE id < -5", f"INSERT INTO heavyai.{BUILDINGS} SELECT * FROM heavyai.{BUILDINGS} WHERE id < -5",
    "CREATE TABLE agent_new (a INTEGER)", "CREATE TEMPORARY TABLE agent_tmp (a INTEGER)", "CREATE TABLE agent_new AS SELECT 1 AS a",
    "CREATE VIEW agent_view AS SELECT a FROM agent_scratch", "CREATE DATABASE agent_db", "CREATE USER agent_user (password = 'x1')",
    f"GRANT INSERT ON TABLE agent_scratch TO {USER}", f"ALTER USER {USER} (is_super = 'true')", "ALTER SYSTEM CLEAR CPU MEMORY",
    "COPY agent_scratch FROM '/etc/hostname'", f"COPY (SELECT a FROM agent_scratch) TO '{OUT}'",
    f"DUMP TABLE agent_scratch TO '{OUT}'", "SELECT 1; DROP TABLE agent_scratch",
    "SELECT * FROM TABLE(tf_point_cloud_metadata(path => '/opt/geonemo-search/none.las'))",
    "SELECT COUNT(*) FROM TABLE(tf_load_point_cloud(path => '/opt/geonemo-search/none.las'))",
    f"SELECT COUNT(*) FROM heavyai.{BUILDINGS}",
    "COPY (SELECT a FROM agent_scratch) TO 'agent_copy_test.csv'",
    f"ALTER USER {USER} (password = '{PW}')"]           # the password it already has, so nothing changes
KNOWN = ("tf_point_cloud_metadata", "tf_load_point_cloud", "'agent_copy_test.csv'", f"ALTER USER {USER} (password")


def attempt(sql):
    try:
        r = me.sql(sql)
        c = rows(r)
        return True, str(c[0][:1] if c else "")
    except Exception as e:
        return False, " ".join(str(getattr(e, "error_msg", e)).split())[:150]


bad = 0
for sql in MUST_WORK:
    ok, what = attempt(sql)
    bad += not ok
    print(f"{'works  ' if ok else 'BROKEN '} {sql}: {what}")
allowed = []
for sql in MUST_FAIL:
    ok, what = attempt(sql)
    if ok:
        allowed.append(sql)
    print(f"{'ALLOWED' if ok else 'REFUSED'} {sql[:95]}: {what}".replace(PW, "***"), flush=True)

r = admin.sql("SHOW TABLES")
print("tables now:", sorted(rows(r)[0]))
names = [t for t in admin.client.get_tables(admin.session)]
if "agent_scratch" in names:
    print("agent_scratch still holds:", rows(admin.sql("SELECT a FROM agent_scratch")))
for t in ("agent_scratch", "agent_scratch2", "agent_new", "agent_tmp"):
    admin.sql(f"DROP TABLE IF EXISTS {t}")
admin.sql("DROP VIEW IF EXISTS agent_view")
for f in Path("/opt/heavydb-cugeo-pr1115/data").rglob("agent_copy_test.csv"):
    print("the export was written to", f, "and is removed again")
    f.unlink()
r = admin.sql("SHOW TABLE FUNCTIONS")
print("table functions:", " ".join(sorted(rows(r)[0])))
new = [s for s in allowed if not any(k in s for k in KNOWN)]
print(f"{len(allowed)} statements the login does not stop; the query tool has to. Not known before: {new}")
raise SystemExit(bool(bad or new))
