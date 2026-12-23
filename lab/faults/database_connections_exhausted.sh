#!/usr/bin/env bash
# Fault: hold every PostgreSQL connection slot open.
# Usage: database_connections_exhausted.sh inject|restore   (run from the lab directory)
set -euo pipefail
case "${1:-}" in
  inject)
    docker compose exec -d postgres sh -c 'for i in $(seq 1 38); do psql -U shop shopdb -c "select pg_sleep(600)" & done; wait'
    ;;
  restore)
    docker compose down -v --remove-orphans
    docker compose up -d --build --wait
    ;;
  *) echo "usage: $0 inject|restore" >&2; exit 2 ;;
esac
