#!/usr/bin/env bash
set -euo pipefail

model=$1
metrics=$2
: "${ML_IMAGE_REPOSITORY:?Set ML_IMAGE_REPOSITORY}"
: "${ML_KUBE_CONTEXT:?Set ML_KUBE_CONTEXT}"
: "${ML_API_BASE_IMAGE:?Set ML_API_BASE_IMAGE to a tested API image}"

kube=(kubectl --context "$ML_KUBE_CONTEXT" --namespace mlops)
previous=$("${kube[@]}" get deployment credit-scoring-api -o 'jsonpath={.spec.template.spec.containers[?(@.name=="api")].image}')
version=$(basename "$model" .joblib)
image="$ML_IMAGE_REPOSITORY:$version"
context=$(mktemp -d)
trap 'rm -rf "$context"' EXIT
cp "$model" "$metrics" "$context/"
cat > "$context/Dockerfile" <<'DOCKER'
ARG BASE_IMAGE
FROM ${BASE_IMAGE}
ARG MODEL_VERSION
COPY *.joblib metrics-*.json /app/models/${MODEL_VERSION}/
ENV ML_MODEL_DIR=/app/models/${MODEL_VERSION}
DOCKER
docker build --platform "${ML_IMAGE_PLATFORM:-linux/amd64}" --build-arg "BASE_IMAGE=$ML_API_BASE_IMAGE" --build-arg "MODEL_VERSION=$version" -t "$image" "$context"

if [[ -n ${ML_KIND_CLUSTER:-} ]]; then
  [[ "$ML_KUBE_CONTEXT" == "kind-$ML_KIND_CLUSTER" ]]
  kind load docker-image --name "$ML_KIND_CLUSTER" "$image"
else
  docker push "$image"
fi

"${kube[@]}" set image deployment/credit-scoring-api "api=$image"
if ! { "${kube[@]}" rollout status deployment/credit-scoring-api --timeout=300s &&
       EXPECTED_MODEL="$(basename "$model")" bash scripts/check_api.sh; }; then
  current=$("${kube[@]}" get deployment credit-scoring-api -o 'jsonpath={.spec.template.spec.containers[?(@.name=="api")].image}')
  if [[ "$current" == "$image" ]]; then
    "${kube[@]}" set image deployment/credit-scoring-api "api=$previous"
    "${kube[@]}" rollout status deployment/credit-scoring-api --timeout=300s
  fi
  exit 1
fi
