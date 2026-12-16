#!/usr/bin/env bash
set -euo pipefail

apply_config() {
  kubectl -n mlops create configmap "$1" --from-file="$2" --dry-run=client -o yaml |
    kubectl -n mlops apply -f -
}

apply_config prometheus-config deployment/monitoring/prometheus.yml
apply_config grafana-datasource deployment/monitoring/datasource.yml
apply_config grafana-provider deployment/monitoring/dashboards.yml
apply_config grafana-dashboard deployment/monitoring/dashboard.json
kubectl -n mlops apply -f deployment/monitoring/workloads.yaml
kubectl -n mlops rollout status deployment/prometheus --timeout=300s
kubectl -n mlops rollout status deployment/grafana --timeout=300s
