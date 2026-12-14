#!/bin/bash
set -e
scripts=$(cd "$(dirname "$0")" && pwd)
bash "$scripts/server_fetch_all.sh"
exec bash "$scripts/release.sh"
