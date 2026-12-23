#!/usr/bin/env bash
# Fault: hold a row lock and queue writers behind it.
# Usage: database_locks.sh inject|restore   (run from the lab directory)
set -euo pipefail
case "${1:-}" in
  inject)
    docker compose exec -d postgres psql -U shop shopdb -c "begin; select * from inventory where sku = 'SKU-2291' for update; select pg_sleep(600);"
    ;;
  restore)
    docker compose down -v --remove-orphans
    docker compose up -d --build --wait
    ;;
  *) echo "usage: $0 inject|restore" >&2; exit 2 ;;
esac
