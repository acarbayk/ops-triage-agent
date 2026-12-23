#!/usr/bin/env bash
# Fault: start a heavy report query as a cron job would.
# Usage: scheduled_job_overload.sh inject|restore   (run from the lab directory)
set -euo pipefail
case "${1:-}" in
  inject)
    docker compose exec -d postgres psql -U shop shopdb -c 'select count(*) from generate_series(1, 200000000)'
    ;;
  restore)
    docker compose down -v --remove-orphans
    docker compose up -d --build --wait
    ;;
  *) echo "usage: $0 inject|restore" >&2; exit 2 ;;
esac
