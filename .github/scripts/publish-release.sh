#!/usr/bin/env bash
# Tags GITHUB_SHA as the next release of the saas (saas-vYYYY.MM.DD.N) and publishes it, with the commits since the
# previous release as its notes. A commit already released keeps its release. Shared by deploy.yml and local_deploy.py.
# Runs in a checkout with the whole history and every tag.
#
# Env: GITHUB_SHA, GH_REPO and gh's credentials.
set -euo pipefail

if [ -z "${GITHUB_SHA:-}" ]; then
  echo "::error::GITHUB_SHA is required" >&2
  exit 1
fi

existing="$(git tag --points-at "$GITHUB_SHA" --list 'saas-v*')"
if [ -n "$existing" ]; then
  echo "already released as $existing"
  exit 0
fi

here="$(cd "$(dirname "$0")" && pwd)"
notes="$(mktemp)"
trap 'rm -f "$notes"' EXIT
tag="$(git tag --list 'saas-v*' | bash "$here/next-version.sh" saas "$(date -u +%Y.%m.%d)")"
previous="$(git tag --list 'saas-v*' --sort=-v:refname | sed -n 1p)"
# Every commit on the first release.
git log --format='- %s (%h)' "${previous:+$previous..}$GITHUB_SHA" > "$notes"
gh release create "$tag" --target "$GITHUB_SHA" --title "saas ${tag#saas-v}" --notes-file "$notes"
echo "released $tag"
