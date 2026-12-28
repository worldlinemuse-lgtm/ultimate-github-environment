#!/usr/bin/env sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ "$#" -eq 0 ]; then
  set -- --workspace "$HERE/demo"
fi
exec python3 "$HERE/native/server.py" "$@"
