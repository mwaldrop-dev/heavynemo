# Paths used by every script in the kit.
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DB_DIR=${DB_DIR:-$KIT/db}                 # HeavyDB's data directory, about 10 GB when loaded
PY=$KIT/venv/bin/python
LAB=$KIT/scripts/heavydb-cugeo
export PYTHONPATH=$KIT/scripts/cugeo KIT DB_DIR
export SCENE_DIR=$KIT/data/image-search/scene TURN_LOCK=$KIT/turn.lock HEAVY_LOG=$DB_DIR/log/heavydb.INFO PYTHONDONTWRITEBYTECODE=1
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=${GPU:-0}   # cuGeo's side uses one GPU: GPU=1 picks another
