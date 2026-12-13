#!/usr/bin/env bash
set -e
OUT_DIR="/mnt/c/Users/acer/.gemini/antigravity/scratch/cc-7"
mkdir -p "$OUT_DIR"
cd ~/serverless-experiment

docker start serverless-lab-control-plane >/dev/null 2>&1 || true
until kubectl get nodes >/dev/null 2>&1; do sleep 2; done
kubectl wait --for=condition=Ready node/serverless-lab-control-plane --timeout=120s
kubectl rollout status deployment/gateway -n openfaas --timeout=120s
kubectl wait --for=condition=Ready pod --all -n openfaas --timeout=120s

# Update handler.py so python3-http returns JSON body
cat << 'PYEOF' > hello-cloud/handler.py
def handle(event, context):
    return {
        "statusCode": 200,
        "body": {
            "message": "Hello from Serverless Computing!",
            "platform": "OpenFaaS",
            "orchestration": "Kubernetes",
            "function": "hello-cloud"
        }
    }
PYEOF

faas-cli build -f hello-cloud.yml
kind load docker-image ankushlearning/hello-cloud:latest --name serverless-lab

kubectl port-forward -n openfaas svc/gateway 8080:8080 >/tmp/pf.log 2>&1 &
PF_PID=$!
trap "kill $PF_PID 2>/dev/null || true" EXIT
for i in $(seq 1 15); do
  if curl -s -o /dev/null http://127.0.0.1:8080/healthz; then break; fi
  sleep 1
done

export OPENFAAS_URL=http://127.0.0.1:8080
PASSWORD=$(kubectl get secret -n openfaas basic-auth -o jsonpath="{.data.basic-auth-password}" | base64 --decode)
echo -n "$PASSWORD" | faas-cli login --gateway "$OPENFAAS_URL" --username admin --password-stdin

kubectl rollout restart deployment/hello-cloud -n openfaas-fn
kubectl rollout status deployment/hello-cloud -n openfaas-fn --timeout=120s

echo "=== VERIFY DEPLOYMENT ==="
faas-cli list | tee "$OUT_DIR/faas_list.txt"
kubectl get pods -n openfaas-fn | tee "$OUT_DIR/pods_1_replica.txt"
kubectl get deployments -n openfaas-fn | tee "$OUT_DIR/deployments_1_replica.txt"

echo "=== PART 7: INVOKE ==="
curl -s -u "admin:$PASSWORD" http://127.0.0.1:8080/function/hello-cloud | tee "$OUT_DIR/invoke_response.json"
echo ""

echo "=== PART 7: INVOKE 5 TIMES ==="
for i in {1..5}; do
  curl -s -u "admin:$PASSWORD" http://127.0.0.1:8080/function/hello-cloud
done

echo "=== PART 7: LOGS ==="
kubectl logs deployment/hello-cloud -n openfaas-fn | tail -n 20 | tee "$OUT_DIR/function_logs.txt"

echo "=== PART 9A: 1 REPLICA (20 SEQUENTIAL) ==="
kubectl scale deployment hello-cloud --replicas=1 -n openfaas-fn
kubectl rollout status deployment/hello-cloud -n openfaas-fn --timeout=120s
curl -s -u "admin:$PASSWORD" http://127.0.0.1:8080/function/hello-cloud >/dev/null
rm -f "$OUT_DIR/latencies_1_replica.txt"
for i in $(seq 1 20); do
  t=$(curl -s -u "admin:$PASSWORD" -o /dev/null -w "%{time_total}" http://127.0.0.1:8080/function/hello-cloud)
  echo "Request $i: $t seconds"
  echo "$t" >> "$OUT_DIR/latencies_1_replica.txt"
done

echo "=== RESOURCE USAGE (1 REPLICA) ==="
kubectl top pods -n openfaas-fn 2>&1 | tee "$OUT_DIR/top_1_replica.txt" || true
docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}" | tee "$OUT_DIR/docker_stats_1_replica.txt"
docker exec serverless-lab-control-plane crictl stats 2>&1 | tee "$OUT_DIR/crictl_stats_1_replica.txt" || true

echo "=== PART 8 & 9B: 2 REPLICAS (20 SEQUENTIAL) ==="
kubectl scale deployment hello-cloud --replicas=2 -n openfaas-fn
kubectl rollout status deployment/hello-cloud -n openfaas-fn --timeout=120s
kubectl get pods -n openfaas-fn | tee "$OUT_DIR/pods_2_replicas.txt"
kubectl get deployments -n openfaas-fn | tee "$OUT_DIR/deployments_2_replicas.txt"

curl -s -u "admin:$PASSWORD" http://127.0.0.1:8080/function/hello-cloud >/dev/null
rm -f "$OUT_DIR/latencies_2_replicas.txt"
for i in $(seq 1 20); do
  t=$(curl -s -u "admin:$PASSWORD" -o /dev/null -w "%{time_total}" http://127.0.0.1:8080/function/hello-cloud)
  echo "Request $i: $t seconds"
  echo "$t" >> "$OUT_DIR/latencies_2_replicas.txt"
done

echo "=== RESOURCE USAGE (2 REPLICAS) ==="
kubectl top pods -n openfaas-fn 2>&1 | tee "$OUT_DIR/top_2_replicas.txt" || true
docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}" | tee "$OUT_DIR/docker_stats_2_replicas.txt"
docker exec serverless-lab-control-plane crictl stats 2>&1 | tee "$OUT_DIR/crictl_stats_2_replicas.txt" || true

echo "=== CLUSTER SNAPSHOT ==="
kubectl get nodes -o wide > "$OUT_DIR/cluster_nodes.txt"
kubectl get pods -n openfaas > "$OUT_DIR/openfaas_pods.txt"

echo "=== DONE ==="
