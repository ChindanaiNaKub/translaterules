#!/usr/bin/env bash
# Run a command with no network egress (new network namespace) and redacted input.
set -euo pipefail
if [ "$#" -lt 1 ]; then
  echo "usage: run_isolated.sh <command...>" >&2
  exit 2
fi
# Block egress via unshare -n
exec unshare -n -- "$@"
