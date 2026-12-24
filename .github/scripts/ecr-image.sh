#!/usr/bin/env bash
# The saas image of a commit in the ECR repository of its environment. Shared by deploy.yml and local_deploy.py.
#   ecr-image.sh registry  writes registry, the account's, to $GITHUB_OUTPUT
#   ecr-image.sh login     the same, and logs docker in to it
#   ecr-image.sh find      whether the image is there already; writes image and exists (true | false) to $GITHUB_OUTPUT
#   ecr-image.sh push      pushes the image, or takes the one another run of the commit pushed first
#   ecr-image.sh require   fails unless the image is there
#
# Env: AWS_REGION; registry and login: ACCOUNT_ID; the others: ECR_REPOSITORY, IMAGE_TAG (the commit) and, find and push, REGISTRY.
set -euo pipefail

fail() {
  echo "::error::$*" >&2
  exit 1
}

need() {
  local var
  for var in "$@"; do
    if [ -z "${!var:-}" ]; then
      fail "$var is required"
    fi
  done
}

describe() {
  aws ecr describe-images --repository-name "$ECR_REPOSITORY" --image-ids "imageTag=$IMAGE_TAG" --region "$AWS_REGION"
}

need AWS_REGION
case "${1:-}" in
  registry | login)
    need ACCOUNT_ID GITHUB_OUTPUT
    host="$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com"
    if [ "$1" = login ]; then
      aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$host"
    fi
    echo "registry=$host" >> "$GITHUB_OUTPUT"
    ;;
  find)
    need REGISTRY ECR_REPOSITORY IMAGE_TAG GITHUB_OUTPUT
    image="$REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG"
    echo "image=$image" >> "$GITHUB_OUTPUT"
    # ECR tags are immutable: a re-run of the same commit keeps its image.
    if found="$(describe 2>&1)"; then
      echo "$image is already in ECR"
      echo "exists=true" >> "$GITHUB_OUTPUT"
    elif [[ "$found" == *ImageNotFoundException* ]]; then
      echo "$image is not in ECR yet"
      echo "exists=false" >> "$GITHUB_OUTPUT"
    else
      fail "cannot check $ECR_REPOSITORY:$IMAGE_TAG in ECR: $found"
    fi
    ;;
  push)
    need REGISTRY ECR_REPOSITORY IMAGE_TAG
    image="$REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG"
    if ! docker push "$image"; then
      # Another run of this commit may have pushed it first: ECR tags are immutable, and that image passed the same tests.
      describe > /dev/null 2>&1 || fail "cannot push $image"
      echo "$image was pushed by another run of this commit"
    fi
    ;;
  require)
    need ECR_REPOSITORY IMAGE_TAG
    # ECR keeps the last 10 images (ERPlora/aws stacks/shared/ecr.tf): an old release may be gone.
    describe > /dev/null || fail "$ECR_REPOSITORY:$IMAGE_TAG is not in ECR (expired by the retention of 10?)"
    ;;
  *) fail "unknown command '${1:-}' (registry | login | find | push | require)" ;;
esac
