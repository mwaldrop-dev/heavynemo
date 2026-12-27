"""Offline test of the SQL check: no server, no GPU."""
import sys

sys.dont_write_bytecode = True
from sqlcheck import check                               # noqa: E402

GOOD = ["SELECT 1", "select count(*) from demo_buildings;", "SELECT tile_id, lon FROM demo_tiles WHERE lat > 40.5 ORDER BY lon LIMIT 5",
        "WITH a AS (SELECT cell, COUNT(*) AS n FROM demo_buildings GROUP BY cell) SELECT MAX(n) FROM a",
        "SELECT 'drop table; it''s fine' AS words", "SELECT ST_Area(g) FROM demo_buildings WHERE id = 5",
        "SELECT \"area\" FROM demo_buildings WHERE area >= 1.5e3 LIMIT 1"]
BAD = ["", " ", ";", "INSERT INTO demo_tiles VALUES (1)", "UPDATE demo_tiles SET lon = 0", "DELETE FROM demo_tiles", "DROP TABLE demo_tiles",
       "CREATE TABLE x (a INTEGER)", "CREATE TABLE x AS SELECT 1", "TRUNCATE TABLE demo_tiles", "ALTER USER imagery_reader (password = 'x')",
       "COPY demo_tiles FROM '/etc/passwd'", "COPY (SELECT 1) TO 'x.csv'", "(SELECT 1)", "SELECT 1; SELECT 2", "SELECT 1; DROP TABLE demo_tiles",
       "SELECT 1;;", "SELECT * FROM TABLE(tf_load_point_cloud(path => '/x.las'))", "select * from table (tf_point_cloud_metadata(path => '/x'))",
       "SELECT * FROM TABLE/**/(tf_load_point_cloud(path => '/x'))", "SELECT * FROM \"tf_load_point_cloud\"('/x')", "SELECT * FROM tf_load_point_cloud('/x')",
       "SELECT * FROM TABLE(generate_series(1, 5))", "WITH a AS (SELECT 1) INSERT INTO x SELECT * FROM a", "WITH a AS (SELECT 1) DELETE FROM x",
       "SELECT 1 -- note", "SELECT /*+ cpu_mode */ 1", "SELECT '\\'; DROP TABLE x; --'", "SELECT 'open", "SELECT \"open", "SELECT 1 \u037e DROP TABLE x",
       "EXPLAIN SELECT 1", "SHOW TABLES", "KILL QUERY '1'", "\"SELECT\" 1", "SELECT 1 INTO x", "SELECT " + "1," * 3000 + "1", None, 5,
       "SELECT * FROM a JOIN (SELECT DISTINCT right_id FROM TABLE(tf_cugeo_st_intersection_join(CURSOR(SELECT 1), CURSOR(SELECT 1)))) n ON a.id = n.right_id",
       "\ufeffSELECT 1", "SELECT $$x$$", "SELECT `a` FROM x"]
wrong = []
for s in GOOD:
    try:
        assert not check(s).endswith(";")
    except ValueError as e:
        wrong.append(("refused", s, str(e)))
for s in BAD:
    try:
        check(s)
        wrong.append(("accepted", s))
    except ValueError:
        pass
print(f"SQL check: {len(GOOD)} accepted and {len(BAD)} refused as they should be" if not wrong else wrong)
raise SystemExit(bool(wrong))
