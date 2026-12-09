#!/usr/bin/env bash
# Show a SQL query's result against the running `postgres` container, and show it again
# each time the control plane announces a change: a live view of a table as events flow
# through the system, refreshed by the events themselves rather than by a timer.
#
# Every row these tables gain is committed before its event is published (commit ->
# Kafka), so re-running the query on each message of base_data.updated or
# data_product.recalculated shows each committed state, and nothing runs while the
# platform is idle (CONTRIBUTING.md, "Waiting").
#
# Usage: watch_table.sh "<SQL QUERY>"
set -euo pipefail

cd "$(dirname "$0")/.."

QUERY="${1:?Usage: watch_table.sh \"<SQL QUERY>\"}"

render() {
  clear 2>/dev/null || true  # no terminal (piped, CI): just append
  echo "── $(date '+%H:%M:%S') ── $1 ── Ctrl+C to stop ──"
  echo
  # -P border=2 draws a boxed grid; -T disables pseudo-tty allocation for predictable
  # piping. stdin is closed so psql cannot swallow the event stream feeding the loop.
  docker compose exec -T postgres psql -U datamesh -d datamesh -P border=2 -c "$QUERY" \
    < /dev/null || echo "⚠️  Query failed (is the stack still starting up?)."
}

trap 'echo; echo "👋 Stopped watching."; exit 0' INT TERM

render "current state"
# One line per event on either topic; `read` blocks until the next one arrives.
docker compose exec -T kafka /opt/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --include 'base_data\.updated|data_product\.recalculated' \
  | while IFS= read -r _; do render "refreshed by an event"; done
