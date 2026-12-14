#!/bin/bash
# Compatibility entry point. Use the complete pinned series.
exec python3 "$(dirname "$0")/prepare_scout.py" "${1:?Android source root required}" "${@:2}"
