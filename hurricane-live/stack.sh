#!/bin/bash
# GeoNeMo's knowledge base without Docker, on 127.0.0.1 only: Postgres 55432, API 8101 and its worker. From image-search/agent-trial/geonemo/stack.sh.
# The program files are the trial's (/opt/geonemo-trial, only read). The database, records and logs are this demo's own, in $HL_DATA.
# The passwords are GeoNeMo's own published development values (deploy/development/development.env). Ends when it is told to, and stops only what it started.
set -uo pipefail
I=/opt/geonemo-trial; R=$I/GeoNeMo; L=${HL_DATA:-/opt/hurricane-live}; D=$L/data; mkdir -p $D/{state,gkb,assets,media,extensions} $L/logs
export PYTHONDONTWRITEBYTECODE=1
set -a
source $R/deploy/development/development.env
for d in GKB CATALOG TELEMETRY AGENTS TOOLS; do l=${d,,}
  declare GEONEMO_${d}_POSTGRES_OWNER=geonemo_${l}_owner GEONEMO_${d}_POSTGRES_MIGRATOR_USER=geonemo_${l}_migrator \
          GEONEMO_${d}_POSTGRES_RUNTIME_USER=geonemo_${l}_runtime GEONEMO_${d}_POSTGRES_DB=geonemo_$l
  m=GEONEMO_${d}_POSTGRES_MIGRATOR_PASSWORD; r=GEONEMO_${d}_POSTGRES_RUNTIME_PASSWORD
  declare GEONEMO_${d}_MIGRATION_DATABASE_URL="postgresql://geonemo_${l}_migrator:${!m}@127.0.0.1:55432/geonemo_$l"
  [ $d = AGENTS ] || declare GEONEMO_${d}_DATABASE_URL="postgresql://geonemo_${l}_runtime:${!r}@127.0.0.1:55432/geonemo_$l"
done
GEONEMO_ACCESS_POSTGRES_RUNTIME_USER=geonemo_access_runtime
GEONEMO_ACCESS_DATABASE_URL="postgresql://geonemo_access_runtime:$GEONEMO_ACCESS_POSTGRES_RUNTIME_PASSWORD@127.0.0.1:55432/geonemo_agents"
GEONEMO_SERVICES_CONFIG=$R/deploy/configs/services.yaml
GEONEMO_EMBEDDING_MODELS_FILE=$R/deploy/configs/embedding-models.yaml
GEONEMO_INFERENCE_GATEWAYS_FILE=$R/deploy/configs/inference-gateways.yaml
GEONEMO_STATE_ROOT=$D/state GEONEMO_GKB_ROOT=$D/gkb GEONEMO_COLLECTION_ASSETS_ROOT=$D/assets GEONEMO_EXTENSION_REGISTRY_ROOT=$D/extensions
GEONEMO_MEDIA_ROOTS="[\"$D/media\"]" GEONEMO_GKB_WRITER_SET_ID=hurricane-live
GEONEMO_AUTH_ENABLED=0 GEONEMO_TRUSTED_NETWORK=1 GEONEMO_COLLECTION_LAYERS_ENABLED=0
GEONEMO_SERVICES_API_ENDPOINT=http://127.0.0.1:8101 GEONEMO_PUBLIC_SERVICES_ENDPOINT=http://127.0.0.1:8101
POSTGRES_USER=geonemo_admin POSTGRES_DB=postgres PGPASSWORD=$GEONEMO_POSTGRES_ADMIN_PASSWORD PGHOST=127.0.0.1 PGPORT=55432
PATH=$I/pg/bin:$R/.venv/bin:$PATH
set +a

pids=()
finish() { trap '' INT TERM HUP; trap - EXIT; for p in "${pids[@]}"; do kill -TERM "$p" 2>/dev/null; done
  for i in $(seq 20); do alive=; for p in "${pids[@]}"; do kill -0 "$p" 2>/dev/null && alive=1; done; [ -z "$alive" ] && break; sleep .5; done
  runuser -u nobody -- $I/pg/bin/pg_ctl -D $L/pgdata stop -m fast -w > /dev/null; echo "GeoNeMo parts stopped"; }
trap finish EXIT; trap 'exit 0' INT TERM HUP
cd /                                                     # Postgres runs as "nobody", who may not open root's folders
if [ ! -f $L/pgdata/PG_VERSION ]; then
  mkdir -p $L/pgdata; chown nobody $L/pgdata; chmod 700 $L/pgdata; new=1
  install -m 600 -o nobody /dev/stdin $L/pw <<< "$GEONEMO_POSTGRES_ADMIN_PASSWORD"
  runuser -u nobody -- $I/pg/bin/initdb -D $L/pgdata -U geonemo_admin -E UTF8 --locale=C.UTF-8 --auth=scram-sha-256 --pwfile=$L/pw > $L/logs/initdb.log 2>&1 || { tail $L/logs/initdb.log; exit 1; }
  rm -f $L/pw
fi
touch $L/logs/postgres.log; chown nobody $L/logs/postgres.log
runuser -u nobody -- $I/pg/bin/pg_ctl -D $L/pgdata -l $L/logs/postgres.log -w -o "-p 55432 -c listen_addresses=127.0.0.1 -c unix_socket_directories=''" start > /dev/null || { tail $L/logs/postgres.log; exit 1; }
if [ -n "${new:-}" ]; then
  bash $R/deploy/images/postgres/initdb/01-service-databases.sh > $L/logs/databases.log 2>&1 || { tail $L/logs/databases.log; exit 1; }
fi
cd $R
geonemo-services database migrate > $L/logs/migrate.log 2>&1 || { tail -20 $L/logs/migrate.log; exit 1; }
geonemo-services api --role toolkit --host 127.0.0.1 --port 8101 > $L/logs/api.log 2>&1 & pids+=($!)
geonemo-services gkb worker > $L/logs/worker.log 2>&1 & pids+=($!)
for i in $(seq 60); do curl -sf http://127.0.0.1:8101/v1/health/live > /dev/null && break; sleep .5; done
curl -sf http://127.0.0.1:8101/v1/health/live > /dev/null || { tail -20 $L/logs/api.log; exit 1; }
echo "GeoNeMo's knowledge base is up after $SECONDS s"; touch $L/run/stack.ready
while :; do for p in "${pids[@]}"; do kill -0 "$p" 2>/dev/null || { echo "a GeoNeMo part ended early"; tail -20 $L/logs/{api,worker}.log; exit 1; }; done; sleep 1; done
