#!/usr/bin/env bash
# Fault: reload nginx with a typo in the proxy directive.
# Usage: bad_deploy_or_config_change.sh inject|restore   (run from the lab directory)
set -euo pipefail
case "${1:-}" in
  inject)
    docker compose exec nginx sh -c 'sed -i s/proxy_pass/proxy_pas/ /etc/nginx/conf.d/default.conf && nginx -s reload'
    ;;
  restore)
    docker compose down -v --remove-orphans
    docker compose up -d --build --wait
    ;;
  *) echo "usage: $0 inject|restore" >&2; exit 2 ;;
esac
