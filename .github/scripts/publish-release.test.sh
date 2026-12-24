#!/usr/bin/env bash
# Tests for publish-release.sh in throwaway git repositories, with a fake gh that records its calls and the notes.
#   bash .github/scripts/publish-release.test.sh
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
failures=0
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 WORK="$work"

mkdir -p "$work/bin"
cat > "$work/bin/gh" <<'FAKE'
#!/usr/bin/env bash
while [ $# -gt 0 ]; do
  if [ "$1" = --notes-file ]; then cp "$2" "$WORK/notes"; shift 2; continue; fi
  printf '%s|' "$1" >> "$WORK/calls"
  shift
done
exit "${GH_EXIT:-0}"
FAKE
chmod +x "$work/bin/gh"

commit() { git -C "$work/repo" -c user.name=ci -c user.email=ci@example.com commit --quiet --allow-empty -m "$1"; git -C "$work/repo" rev-parse HEAD; }

# publish <commit> [VAR=value...]: prints ok or FAILS.
publish() {
  local sha="$1"
  shift
  rm -f "$work/calls" "$work/notes"
  touch "$work/calls"
  if (cd "$work/repo" && env PATH="$work/bin:$PATH" GITHUB_SHA="$sha" "$@" bash "$here/publish-release.sh") \
    > "$work/log" 2>&1; then echo ok; else echo FAILS; fi
}

expect() {
  if [ "$3" = "$2" ]; then
    echo "ok   - $1"
  else
    echo "FAIL - $1: expected '$2', got '$3'"
    failures=$((failures + 1))
  fi
}

git init --quiet -b main "$work/repo"
first="$(commit one)"
second="$(commit two)"
today="$(date -u +%Y.%m.%d)"

expect "the first release goes out" "ok" "$(publish "$second")"
expect "it is tagged and titled by the day" \
  "release|create|saas-v$today.1|--target|$second|--title|saas $today.1|" "$(cat "$work/calls")"
expect "its notes carry every commit" "- two - one" "$(sed -E 's/ \([0-9a-f]+\)$//' "$work/notes" | tr '\n' ' ' | sed 's/ $//')"

git -C "$work/repo" tag "saas-v$today.1" "$first"
expect "the next one of the day goes out" "ok" "$(publish "$second")"
expect "it takes the next number" "saas-v$today.2" "$(cut -d'|' -f3 "$work/calls")"
expect "its notes start at the previous release" "- two" "$(sed -E 's/ \([0-9a-f]+\)$//' "$work/notes")"

expect "a commit already released keeps its release" "ok" "$(publish "$first")"
expect "nothing is created for it" "" "$(cat "$work/calls")"
expect "a release GitHub refuses fails" "FAILS" "$(publish "$second" GH_EXIT=1)"
expect "a missing commit fails" "FAILS" "$(publish "")"

if [ "$failures" -gt 0 ]; then
  echo "$failures test(s) failed"
  exit 1
fi
echo "all tests passed"
