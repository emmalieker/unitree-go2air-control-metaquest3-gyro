#!/usr/bin/env bash
# run_with_twin.sh - run go2_metaquest3_gyro.py against the digital twin instead of the dog.
#
# Usage:  ./run_with_twin.sh   (starts the twin via its twin_autostart.sh if none is running)
#         (optional) PYTHON=~/.venvs/go2/bin/python TWIN_DIR=/path/to/twin ./run_with_twin.sh
#
# How: puts the twin's twin_shim/ first on PYTHONPATH (so `import unitree_webrtc_connect`
# loads the twin stand-in) and sets GO2_TWIN=1, which applies TWIN_PRESET in the script
# (ROBOT_CONNECT True, CAMERA_SOURCE "dog", DRY_RUN False). The script refuses GO2_TWIN=1
# if the real library was loaded. Run the script directly to use the real dog.
#
# Author: Emma L. D. Lieker, 2026-12-10, Version 1.1.0

# ---- MASTER VALUES ------------------------------------------------------------
HERE="$(cd "$(dirname "$0")" && pwd)"
TWIN_DIR="${TWIN_DIR:-$HERE/../unitree-go2air-digital-twin}"   # sibling folder in Robotics/
PY="${PYTHON:-python3}"
SCRIPT="go2_metaquest3_gyro.py"
# -------------------------------------------------------------------------------

if [ ! -d "$TWIN_DIR/twin_shim/unitree_webrtc_connect" ]; then
  echo "Twin shim not found in $TWIN_DIR/twin_shim (set TWIN_DIR=...)"; exit 1
fi
PYTHON="$PY" bash "$TWIN_DIR/twin_autostart.sh" || exit 1
cd "$HERE" || exit 1
GO2_TWIN=1 PYTHONPATH="$TWIN_DIR/twin_shim${PYTHONPATH:+:$PYTHONPATH}" exec "$PY" "$SCRIPT" "$@"
