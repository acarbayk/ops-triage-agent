#!/usr/bin/env bash
# Fault: cap the API container at 64 MB and start a memory hog.
# Usage: memory_exhaustion.sh inject|restore   (run from the lab directory)
set -euo pipefail
case "${1:-}" in
  inject)
    docker update --memory 64m --memory-swap 64m ops-lab-shop-api-1
    docker compose exec -d shop-api python -c 'x = bytearray(10**9)'
    ;;
  restore)
    docker compose down -v --remove-orphans
    docker compose up -d --build --wait
    ;;
  *) echo "usage: $0 inject|restore" >&2; exit 2 ;;
esac
