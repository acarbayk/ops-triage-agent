#!/usr/bin/env bash
# Fault: fill the PostgreSQL data volume with a ballast file.
# Usage: disk_full.sh inject|restore   (run from the lab directory)
set -euo pipefail
case "${1:-}" in
  inject)
    docker compose exec postgres sh -c 'dd if=/dev/zero of=/var/lib/postgresql/data/ballast bs=1M || true'
    ;;
  restore)
    docker compose down -v --remove-orphans
    docker compose up -d --build --wait
    ;;
  *) echo "usage: $0 inject|restore" >&2; exit 2 ;;
esac
