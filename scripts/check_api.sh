#!/usr/bin/env bash
set -euo pipefail
log=$(mktemp)
kubectl --context "${ML_KUBE_CONTEXT:-$(kubectl config current-context)}" -n mlops port-forward --address 127.0.0.1 svc/credit-scoring-api :8000 > "$log" 2>&1 &
forward=$!
trap 'kill "$forward" 2>/dev/null || true; rm -f "$log"' EXIT
port=
for attempt in {1..20}; do
  port=$(sed -n 's/^Forwarding from 127\.0\.0\.1:\([0-9]*\) ->.*/\1/p' "$log" | head -1)
  [[ -z "$port" ]] || break
  kill -0 "$forward"
  sleep 1
done
test -n "$port"
url="http://127.0.0.1:$port"
curl -fsS --max-time 10 "$url/health" | python3 -c 'import json, os, sys; data = json.load(sys.stdin); expected = os.getenv("EXPECTED_MODEL"); assert data["status"] == "ok" and (expected is None or data["model"] == expected), data; print(data)'
printf '\n'
curl -fsS --max-time 10 -H 'Content-Type: application/json' --data '{"age":42,"income":40000,"tenure_months":24,"plan":"plus","region":"west"}' "$url/predict"
printf '\n'
curl -fsS --max-time 10 "$url/metrics" | awk '/^mlops_http_requests_total.*route="\/predict"/ {print; found=1} END {exit !found}'
