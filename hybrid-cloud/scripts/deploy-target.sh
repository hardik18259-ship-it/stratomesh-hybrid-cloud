#!/usr/bin/env bash
set -euo pipefail
runtime="$1"; image="$2"; build="$3"
[[ "$image" =~ ^hybrid-lab:build-[0-9]+$ && "$build" =~ ^[0-9]+$ ]]
health() {
    for attempt in $(seq 1 30); do
        if curl --fail --silent --max-time 2 http://127.0.0.1:8081/health | python3 -c 'import json,sys; x=json.load(sys.stdin); assert x["status"]=="ok" and x["version"]==sys.argv[1]' "$build" 2>/dev/null; then return 0; fi
        sleep 2
    done
    return 1
}
if [[ "$runtime" == docker ]]; then
    # Host networking ensures host INPUT firewall rules apply (no Docker DNAT/published ports).
    if docker inspect hybrid-sample-previous >/dev/null 2>&1; then
        echo "Previous rollback container exists; inspect manually before proceeding." >&2; exit 1
    fi
    had_previous=false
    if docker inspect hybrid-sample >/dev/null 2>&1; then
        docker stop hybrid-sample
        docker rename hybrid-sample hybrid-sample-previous
        had_previous=true
    fi
    if docker run -d --name hybrid-sample --network host --restart unless-stopped --read-only --cap-drop ALL --security-opt no-new-privileges "$image" && health; then
        if "$had_previous"; then docker rm hybrid-sample-previous; fi
        echo "Docker application healthy, build $build"
    else
        docker rm -f hybrid-sample >/dev/null 2>&1 || true
        if "$had_previous"; then docker rename hybrid-sample-previous hybrid-sample; docker start hybrid-sample; fi
        echo "Deployment failed health validation; previous container restored if available" >&2
        exit 1
    fi
elif [[ "$runtime" == k3s ]]; then
    k() { sudo -n k3s kubectl "$@"; }
    if docker inspect hybrid-sample >/dev/null 2>&1; then echo "Remove Docker deployment before switching runtime"; exit 1; fi
    had_previous=false
    if k get deployment hybrid-sample >/dev/null 2>&1; then had_previous=true; fi
    if k apply -f - <<YAML
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hybrid-sample
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: hybrid-sample
  template:
    metadata:
      labels:
        app: hybrid-sample
    spec:
      hostNetwork: true
      dnsPolicy: ClusterFirstWithHostNet
      containers:
      - name: web
        image: docker.io/library/$image
        imagePullPolicy: Never
        ports:
        - containerPort: 8081
        securityContext:
          runAsNonRoot: true
          runAsUser: 10001
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop: ["ALL"]
        readinessProbe:
          httpGet:
            path: /health
            port: 8081
          periodSeconds: 3
YAML
    then
        if k rollout status deployment/hybrid-sample --timeout=120s && health; then echo "K3s application healthy, build $build"; exit 0; fi
    fi
    if "$had_previous"; then k rollout undo deployment/hybrid-sample || true; else k delete deployment hybrid-sample --ignore-not-found || true; fi
    echo "K3s deployment failed; inspect rollback and pod status" >&2; exit 1
else
    echo "Unknown runtime" >&2; exit 1
fi
