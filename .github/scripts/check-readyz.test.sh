#!/usr/bin/env bash
# Tests for check-readyz.sh with a fake curl that records its arguments.
#   bash .github/scripts/check-readyz.test.sh
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
failures=0
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
export CALLS_LOG="$work/calls.log"

mkdir -p "$work/bin"
cat > "$work/bin/curl" <<'FAKE'
#!/usr/bin/env bash
echo "$*" >> "$CALLS_LOG"
exit "${CURL_EXIT:-0}"
FAKE
chmod +x "$work/bin/curl"

readyz() {
  : > "$CALLS_LOG"
  if env PATH="$work/bin:$PATH" ALB_DNS_NAME=alb.example.com READYZ_HOST=pre.erplora.com "$@" \
    bash "$here/check-readyz.sh" > /dev/null 2>&1; then echo ok; else echo FAILS; fi
}

expect() {
  if [ "$3" = "$2" ]; then
    echo "ok   - $1"
  else
    echo "FAIL - $1: expected '$2', got '$3'"
    failures=$((failures + 1))
  fi
}

expect "an environment that is ready passes" "ok" "$(readyz)"
expect "it is asked through the balancer, by its host, with retries" \
  "--fail --silent --show-error --max-time 10 --retry 10 --retry-delay 15 --retry-all-errors --connect-to pre.erplora.com:443:alb.example.com:443 https://pre.erplora.com/readyz" \
  "$(cat "$CALLS_LOG")"
expect "one that never is ready fails" "FAILS" "$(readyz CURL_EXIT=22)"
expect "a missing balancer fails" "FAILS" "$(readyz ALB_DNS_NAME=)"
expect "a missing host fails" "FAILS" "$(readyz READYZ_HOST=)"

if [ "$failures" -gt 0 ]; then
  echo "$failures test(s) failed"
  exit 1
fi
echo "all tests passed"
