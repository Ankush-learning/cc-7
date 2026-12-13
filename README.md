# Experiment 7: Deploy and Evaluate Serverless Framework on Kubernetes

> **Cloud Computing Lab — Experiment 7**  
> Deploying **OpenFaaS Community Edition** on a local **Kind (Kubernetes IN Docker)** cluster inside **WSL2 Ubuntu**, packaging and deploying a Python serverless function (`hello-cloud`), scaling replicas from 1 to 2, and evaluating HTTP response time and container resource utilization.

---

## 1. Aim & Architecture

- **Target:** Deploy a Python serverless function (`hello-cloud`) on **OpenFaaS** running on **Kubernetes (`serverless-lab`)**, invoke it via HTTP through the OpenFaaS Gateway, scale it horizontally, and benchmark its latency and resource footprint.
- **Toolchain & Versions:**
  - **OS / Environment:** Windows 11 + WSL2 (`Ubuntu 26.04`, 7.61 GiB RAM allocated)
  - **Container Runtime:** Docker `29.1.3`
  - **Kubernetes Cluster:** Kind `v0.33.0` (`kindest/node:v1.35.0`, cluster name: `serverless-lab`)
  - **Kubernetes CLI & Package Manager:** `kubectl v1.37.4`, `helm v3.22.2` / `v4.3.3`
  - **Serverless Framework:** `arkade v0.12.1`, `faas-cli v0.18.18`, OpenFaaS CE (`openfaas-15.0.18` Helm chart)
  - **Function Template:** `python3-http` (`ghcr.io/openfaas/of-watchdog:0.12.5` + `python:3.12-alpine` + Flask/Waitress)

---

## 2. Serverless Function (`hello-cloud`)

[`hello-cloud/handler.py`](hello-cloud/handler.py):
```python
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
```

> **Note:** In the `python3-http` template (`index.py`), returning `{"statusCode": 200, "body": {...}}` instructs `format_body()` to serialize the dictionary as a JSON HTTP response. Also, because OpenFaaS CE enforces public-registry verification on `faas-cli deploy`, the locally built `ankushlearning/hello-cloud:latest` image was loaded directly into Kind (`kind load docker-image`) and deployed into the `openfaas-fn` namespace with `imagePullPolicy: IfNotPresent`, routed through the OpenFaaS Gateway.

### Invocation Response (`invoke_response.json`)
```json
{"function":"hello-cloud","message":"Hello from Serverless Computing!","orchestration":"Kubernetes","platform":"OpenFaaS"}
```

---

## 3. Observation Tables

### Table 1: Deployment Observations

| Parameter | Observation |
| :--- | :--- |
| **Kubernetes cluster** | `serverless-lab` |
| **Node status** | `Ready` (`serverless-lab-control-plane`, `v1.35.0`) |
| **Framework** | OpenFaaS (`openfaas-15.0.18`) |
| **Function** | `hello-cloud` |
| **Programming language** | Python (`3.12-alpine`, `python3-http`) |
| **Initial replicas** | `1` (`1/1` Ready) |
| **Scaled replicas** | `2` (`2/2` Ready) |
| **Function status** | `Running` (`48` invocations recorded in `faas-cli list`) |

---

### Table 2: Performance Observations (20 Sequential Requests after Warm-up)

*(Resource usage measured via `crictl stats` inside the Kind node and `docker stats --no-stream` on the host, since `metrics-server` is not installed in a default Kind cluster — `kubectl top` returned `Metrics API not available`.)*

| Measurement | One Replica | Two Replicas |
| :--- | :---: | :---: |
| **Number of requests** | 20 | 20 |
| **Average response time** | **6.146 ms** (`0.00615 s`) | **5.402 ms** (`0.00540 s`) |
| **Median response time** | **5.075 ms** (`0.00508 s`) | **5.309 ms** (`0.00531 s`) |
| **Minimum response time** | **4.005 ms** (`0.00401 s`) | **4.571 ms** (`0.00457 s`) |
| **Maximum response time** | **27.251 ms** (`0.02725 s`) | **7.419 ms** (`0.00742 s`) |
| **Total time (20 requests)** | **0.1229 s** | **0.1080 s** |
| **CPU usage (`crictl stats`)** | `0.01%` (1 pod) | `0.03%` total (`0.02%` + `0.01%` across 2 pods) |
| **Memory usage (`crictl stats`)** | **26.04 MB** (1 pod) | **52.03 MB** total (`26.25 MB` + `25.78 MB`) |
| **Kind node usage (`docker stats`)** | `15.38%` CPU / `672.2 MiB` | `12.57%` CPU / `705.6 MiB` |

---

## 4. Graphs & Visual Analysis

### Response Time Comparison (`graphs/response_time_comparison.png`)
![Response Time Comparison](graphs/response_time_comparison.png)

### Latency Distribution (`graphs/latency_distribution.png`)
![Latency Distribution](graphs/latency_distribution.png)

### Container Memory Footprint (`graphs/resource_usage.png`)
![Container Memory Footprint](graphs/resource_usage.png)

---

## 5. Key Observations

1. **Sub-10 ms Steady-State Latency:** After a single warm-up request, both 1-replica and 2-replica deployments served sequential HTTP requests through the OpenFaaS Gateway in **~5 ms** median latency (`5.08 ms` vs `5.31 ms`).
2. **Tail-Latency Spike vs. Stability:** Under 1 replica, Request 5 experienced a transient spike to **27.25 ms**, raising the average to `6.15 ms`. With 2 replicas, the maximum latency stayed at **7.42 ms** (`5.40 ms` average).
3. **Sequential vs. Concurrent Scaling:** As noted in the lab manual, sequential requests (`for i in {1..20}`) do not saturate a single pod, so median latency stays nearly identical (`~5.1–5.3 ms`). Multiple replicas primarily improve **throughput and availability under concurrent load** and provide fault tolerance if one pod restarts.
4. **Lightweight Serverless Footprint:** Each `hello-cloud` Python + `of-watchdog` container consumed only **~26 MB of RAM** and **0.01–0.02% idle CPU**, scaling linearly to **52.03 MB** when replicated to 2 pods.

---

## 6. Repository Structure & Cleanup

```text
cc-7/
├── README.md                              # Experiment report, tables, observations & graphs
├── results.csv                            # Aggregated latency & resource metrics
├── run_all.sh                             # Automated deploy, scale & benchmark script
├── generate_graphs.py                     # Generates summary stats & PNG charts
├── hello-cloud.yml                        # OpenFaaS stack configuration
├── hello-cloud/
│   ├── handler.py                         # Python serverless function handler
│   └── requirements.txt                   # Function dependencies
├── graphs/
│   ├── response_time_comparison.png       # Per-request & summary latency chart
│   ├── latency_distribution.png           # Boxplot of 1 vs 2 replica latencies
│   └── resource_usage.png                 # Container memory footprint in Kind
├── invoke_response.json                   # Captured JSON output from function
├── faas_list.txt                          # faas-cli list output
├── function_logs.txt                      # kubectl logs from hello-cloud
├── latencies_1_replica.txt                # Raw 20-request timings (1 replica)
├── latencies_2_replicas.txt               # Raw 20-request timings (2 replicas)
├── pods_1_replica.txt / pods_2_replicas.txt
├── deployments_1_replica.txt / deployments_2_replicas.txt
├── crictl_stats_1_replica.txt / crictl_stats_2_replicas.txt
├── docker_stats_1_replica.txt / docker_stats_2_replicas.txt
├── cluster_nodes.txt / openfaas_pods.txt
└── .gitignore
```

### Cleanup Commands (Part 11)
```bash
faas-cli remove hello-cloud
helm uninstall openfaas -n openfaas
kubectl delete namespace openfaas openfaas-fn
kind delete cluster --name serverless-lab
```
