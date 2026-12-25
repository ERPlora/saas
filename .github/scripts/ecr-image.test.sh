#!/usr/bin/env bash
# Tests for ecr-image.sh with a fake aws CLI and a fake docker that record their calls.
#   bash .github/scripts/ecr-image.test.sh
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
failures=0
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# IN_ECR: yes, no, denied, or pushed (only there once docker push has run: another run's image).
mkdir -p "$work/bin"
cat > "$work/bin/aws" <<'FAKE'
#!/usr/bin/env bash
echo "aws $*" >> "$CALLS_LOG"
if [ "$2" = get-login-password ]; then echo secret; exit 0; fi
case "$IN_ECR" in
  yes) echo '{"imageDetails": []}'; exit 0 ;;
  pushed) if grep -q '^docker push' "$CALLS_LOG"; then exit 0; fi ;;
  denied) echo "An error occurred (AccessDeniedException) when calling DescribeImages" >&2; exit 254 ;;
esac
echo "An error occurred (ImageNotFoundException) when calling DescribeImages" >&2
exit 254
FAKE
cat > "$work/bin/docker" <<'FAKE'
#!/usr/bin/env bash
echo "docker $*" >> "$CALLS_LOG"
if [ "$1" = login ]; then echo "password $(cat)" >> "$CALLS_LOG"; fi
if [ "$1" = push ]; then exit "${PUSH_EXIT:-0}"; fi
FAKE
chmod +x "$work/bin/aws" "$work/bin/docker"
export CALLS_LOG="$work/calls.log"
registry=111122223333.dkr.ecr.eu-west-1.amazonaws.com

# image <command> [VAR=value...]: runs ecr-image.sh; prints its GITHUB_OUTPUT and ok, or FAILS.
image() {
  local command="$1" result=ok
  shift
  : > "$work/output"
  : > "$CALLS_LOG"
  env PATH="$work/bin:$PATH" AWS_REGION=eu-west-1 ACCOUNT_ID=111122223333 REGISTRY="$registry" \
    ECR_REPOSITORY=erplora/saas-pre IMAGE_TAG=abc GITHUB_OUTPUT="$work/output" IN_ECR=no "$@" \
    bash "$here/ecr-image.sh" "$command" > "$work/log" 2>&1 || result=FAILS
  tr '\n' ' ' < "$work/output"
  echo "$result"
}

expect() {
  if [ "$3" = "$2" ]; then
    echo "ok   - $1"
  else
    echo "FAIL - $1: expected '$2', got '$3'"
    failures=$((failures + 1))
  fi
}

expect "login tells the registry of the account" "registry=$registry ok" "$(image login)"
expect "login hands docker the password on stdin" \
  "docker login --username AWS --password-stdin $registry password secret" \
  "$(grep -E '^(docker|password)' "$CALLS_LOG" | tr '\n' ' ' | sed 's/ $//')"

expect "registry only tells it" "registry=$registry ok" "$(image registry)"
expect "registry calls nobody" "" "$(cat "$CALLS_LOG")"

name="image=$registry/erplora/saas-pre:abc"
expect "an image in ECR is found" "$name exists=true ok" "$(image find IN_ECR=yes)"
expect "find asks for the tag in the environment's own repository" \
  "aws ecr describe-images --repository-name erplora/saas-pre --image-ids imageTag=abc --region eu-west-1" \
  "$(cat "$CALLS_LOG")"
expect "an image that is not in ECR is to be built" "$name exists=false ok" "$(image find)"
expect "an answer that says neither fails" "$name FAILS" "$(image find IN_ECR=denied)"

expect "push pushes the image" "ok" "$(image push)"
expect "push names it whole" "docker push $registry/erplora/saas-pre:abc" "$(cat "$CALLS_LOG")"
expect "a push another run got ahead of is fine" "ok" "$(image push PUSH_EXIT=1 IN_ECR=pushed)"
expect "a push that fails, with no such image, fails" "FAILS" "$(image push PUSH_EXIT=1)"

expect "require passes with the image in ECR" "ok" "$(image require IN_ECR=yes)"
expect "require fails without it" "FAILS" "$(image require)"
expect "an unknown command fails" "FAILS" "$(image erase)"
expect "a missing region fails" "FAILS" "$(image find AWS_REGION=)"
expect "a missing tag fails" "FAILS" "$(image find IMAGE_TAG=)"

if [ "$failures" -gt 0 ]; then
  echo "$failures test(s) failed"
  exit 1
fi
echo "all tests passed"
