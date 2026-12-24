#!/usr/bin/env bash
# Waits for /readyz of the environment's host to answer. Through the ALB by name, so it also works before the DNS
# cutover. Shared by deploy.yml and local_deploy.py.
#
# Env: ALB_DNS_NAME, READYZ_HOST (erplora.com | pre.erplora.com, both on the same ALB).
set -euo pipefail

for var in ALB_DNS_NAME READYZ_HOST; do
  if [ -z "${!var:-}" ]; then
    echo "::error::$var is required" >&2
    exit 1
  fi
done

curl --fail --silent --show-error --max-time 10 \
  --retry 10 --retry-delay 15 --retry-all-errors \
  --connect-to "$READYZ_HOST:443:$ALB_DNS_NAME:443" \
  "https://$READYZ_HOST/readyz"
