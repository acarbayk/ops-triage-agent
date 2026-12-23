#!/usr/bin/env bash
# Fault: serve a TLS certificate that expired a day ago.
# Usage: certificate_expiry.sh inject|restore   (run from the lab directory)
set -euo pipefail
case "${1:-}" in
  inject)
    docker compose exec nginx sh -c 'faketime -f -2d openssl req -x509 -newkey rsa:2048 -nodes -keyout /tmp/k -out /tmp/c -days 1 -subj /CN=shop.example.test && nginx -s reload'
    ;;
  restore)
    docker compose down -v --remove-orphans
    docker compose up -d --build --wait
    ;;
  *) echo "usage: $0 inject|restore" >&2; exit 2 ;;
esac
