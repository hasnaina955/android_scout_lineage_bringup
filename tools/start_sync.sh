#!/bin/bash
# Compatibility entry point for the current LineageOS tree.
exec bash "$(dirname "$0")/server_fetch_all.sh" "$@"
