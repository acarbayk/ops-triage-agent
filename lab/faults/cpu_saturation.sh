#!/usr/bin/env bash
# Fault: burn every CPU in the API container.
# Usage: cpu_saturation.sh inject|restore   (run from the lab directory)
set -euo pipefail
case "${1:-}" in
  inject)
    docker compose exec -d shop-api sh -c 'for i in 1 2 3 4; do (while :; do :; done) & done; wait'
    ;;
  restore)
    docker compose down -v --remove-orphans
    docker compose up -d --build --wait
    ;;
  *) echo "usage: $0 inject|restore" >&2; exit 2 ;;
esac
