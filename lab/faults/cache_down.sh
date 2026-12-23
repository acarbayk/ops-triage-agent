#!/usr/bin/env bash
# Fault: stop Redis.
# Usage: cache_down.sh inject|restore   (run from the lab directory)
set -euo pipefail
case "${1:-}" in
  inject)
    docker compose stop redis
    ;;
  restore)
    docker compose down -v --remove-orphans
    docker compose up -d --build --wait
    ;;
  *) echo "usage: $0 inject|restore" >&2; exit 2 ;;
esac
