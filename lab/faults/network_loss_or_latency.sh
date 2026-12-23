#!/usr/bin/env bash
# Fault: add 300 ms delay and 30 percent loss to the API container.
# Usage: network_loss_or_latency.sh inject|restore   (run from the lab directory)
set -euo pipefail
case "${1:-}" in
  inject)
    docker compose exec --privileged shop-api tc qdisc add dev eth0 root netem delay 300ms loss 30%
    ;;
  restore)
    docker compose down -v --remove-orphans
    docker compose up -d --build --wait
    ;;
  *) echo "usage: $0 inject|restore" >&2; exit 2 ;;
esac
