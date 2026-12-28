How to run GeoNeMo d7d7f93 for this demo without its Docker stack (cloud workspace, 2026-12-28)
1. `uv sync --extra dev` in the GeoNeMo checkout.
2. PostGIS container `imresamu/postgis:16-3.4` with GeoNeMo's `deploy/images/postgres/initdb` mounted. Settings: `docker compose --profile administration --env-file deploy/development/development.env -f deploy/compose.yml config --format json`, one env file per service.
3. In those env files point the database at the local port, paths under /app and /var/lib/geonemo at local folders, and set GEONEMO_AUTH_ENABLED=0 (local throwaway only), GEONEMO_AGENTS_ENABLED=0.
4. GEONEMO_PARTS_FILE = a copy of deploy/development/parts.yaml with `parts: []`; embedding-models.yaml with `profiles: []` (the packs aren't installed by uv sync).
5. `geonemo-services database migrate`, then `geonemo-services api --role toolkit --port 8101` and `geonemo-services gkb worker`.
6. Run finder.py kb, checker.py kb, brief.py 1, finder.py hb, checker.py hb, brief.py 2, brief.py 1b, export.py.
Records: knowledge-base.tar.gz (Markdown) and database.sql.gz.
