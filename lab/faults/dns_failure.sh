#!/usr/bin/env bash
# Fault: point nginx at a resolver that never answers.
# Usage: dns_failure.sh inject|restore   (run from the lab directory)
set -euo pipefail
case "${1:-}" in
  inject)
    docker compose exec nginx sh -c 'sed -i s/127.0.0.11/10.255.255.1/ /etc/nginx/conf.d/default.conf && nginx -s reload'
    ;;
  restore)
    docker compose down -v --remove-orphans
    docker compose up -d --build --wait
    ;;
  *) echo "usage: $0 inject|restore" >&2; exit 2 ;;
esac
