#!/usr/bin/env bash
# Reconstruye Lindverne Sunbringer con el motor de Blender (bpy 5.0.1) y renderiza.
# Uso:  ./run.sh          -> todo + renders
#       ./run.sh fast     -> solo geometría/rig (sin renders)
set -euo pipefail
cd "$(dirname "$0")/.."

export LD_LIBRARY_PATH="/home/user/blender/xlibs"
PY="/home/user/blender/.venv/bin/python"

# Si falta el venv o bpy, crearlo (requiere pip).
if [ ! -x "$PY" ]; then
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install bpy numpy pillow
fi
# Stubs de las librerías X/GL que faltan en el sandbox.
if [ ! -f xlibs/libGL.so.1 ]; then
  python3 xlibs/gen.py
fi

"$PY" lindverne/build.py -- 3 "$@"
