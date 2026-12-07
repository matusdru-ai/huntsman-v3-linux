#!/bin/bash
# Read-only test for Huntsman V3 Pro keyboards. Changes nothing. Paste the output into a GitHub issue.
exec python3 "$(cd "$(dirname "$0")" && pwd)/huntsman_v3/probe.py" "$@"
