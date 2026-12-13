import csv
import os
import statistics
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

os.makedirs("graphs", exist_ok=True)


def load_latencies_ms(path):
    with open(path) as f:
        return [float(line.strip()) * 1000.0 for line in f if line.strip()]


lat1 = load_latencies_ms("latencies_1_replica.txt")
lat2 = load_latencies_ms("latencies_2_replicas.txt")

stats = {
    "1 Replica": {
        "n": len(lat1),
        "avg_ms": statistics.mean(lat1),
        "median_ms": statistics.median(lat1),
        "min_ms": min(lat1),
        "max_ms": max(lat1),
        "total_s": sum(lat1) / 1000.0,
        "cpu_pct": 0.01,
        "mem_mb": 26.04,
    },
    "2 Replicas": {
        "n": len(lat2),
        "avg_ms": statistics.mean(lat2),
        "median_ms": statistics.median(lat2),
        "min_ms": min(lat2),
        "max_ms": max(lat2),
        "total_s": sum(lat2) / 1000.0,
        "cpu_pct": 0.03,      # 0.02% + 0.01%
        "mem_mb": 52.03,      # 26.25 MB + 25.78 MB
    },
}

with open("results.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["configuration", "requests", "avg_ms", "median_ms", "min_ms", "max_ms", "total_s", "cpu_pct", "mem_mb"])
    for k, v in stats.items():
        w.writerow([k, v["n"], round(v["avg_ms"], 3), round(v["median_ms"], 3),
                    round(v["min_ms"], 3), round(v["max_ms"], 3),
                    round(v["total_s"], 4), v["cpu_pct"], v["mem_mb"]])

for k, v in stats.items():
    print(f"{k}: avg={v['avg_ms']:.3f} ms, median={v['median_ms']:.3f} ms, "
          f"min={v['min_ms']:.3f} ms, max={v['max_ms']:.3f} ms, total={v['total_s']:.4f} s")

# 1. Per-request latency + Avg/Min/Max bar comparison
fig, axes = plt.subplots(1, 2, figsize=(12, 4.3))
reqs = list(range(1, len(lat1) + 1))

axes[0].plot(reqs, lat1, marker="o", linewidth=1.8, label="1 Replica", color="#2563eb")
axes[0].plot(reqs, lat2, marker="s", linewidth=1.8, label="2 Replicas", color="#f97316")
axes[0].set_xticks(reqs)
axes[0].set_xlabel("Request Number")
axes[0].set_ylabel("Response Time (ms)")
axes[0].set_title("Per-Request Response Time (20 Sequential Requests)")
axes[0].grid(True, linestyle="--", alpha=0.4)
axes[0].legend()

metrics = ["Average", "Median", "Minimum", "Maximum"]
v1 = [stats["1 Replica"]["avg_ms"], stats["1 Replica"]["median_ms"], stats["1 Replica"]["min_ms"], stats["1 Replica"]["max_ms"]]
v2 = [stats["2 Replicas"]["avg_ms"], stats["2 Replicas"]["median_ms"], stats["2 Replicas"]["min_ms"], stats["2 Replicas"]["max_ms"]]
x = range(len(metrics))
w = 0.36
b1 = axes[1].bar([i - w / 2 for i in x], v1, w, label="1 Replica", color="#2563eb")
b2 = axes[1].bar([i + w / 2 for i in x], v2, w, label="2 Replicas", color="#f97316")
axes[1].set_xticks(list(x))
axes[1].set_xticklabels(metrics)
axes[1].set_ylabel("Response Time (ms)")
axes[1].set_title("Latency Summary: 1 Replica vs 2 Replicas")
axes[1].set_ylim(0, max(max(v1), max(v2)) * 1.2)
for b in list(b1) + list(b2):
    h = b.get_height()
    axes[1].text(b.get_x() + b.get_width() / 2, h + 0.4, f"{h:.2f}", ha="center", va="bottom", fontsize=8)
axes[1].legend()

plt.tight_layout()
plt.savefig("graphs/response_time_comparison.png", dpi=150)
plt.close()

# 2. Latency Distribution Boxplot
plt.figure(figsize=(7.5, 4.3))
bp = plt.boxplot([lat1, lat2], tick_labels=["1 Replica", "2 Replicas"], patch_artist=True, widths=0.45)
colors = ["#93c5fd", "#fdba74"]
for patch, c in zip(bp["boxes"], colors):
    patch.set_facecolor(c)
plt.ylabel("Response Time (ms)")
plt.title("Response Time Distribution: 1 Replica vs 2 Replicas")
plt.grid(True, axis="y", linestyle="--", alpha=0.4)
plt.tight_layout()
plt.savefig("graphs/latency_distribution.png", dpi=150)
plt.close()

# 3. Resource Usage: Function Pods & Cluster Components (crictl stats)
labels = ["hello-cloud\n(1 Replica)", "hello-cloud\n(2 Replicas Total)", "gateway\n(OpenFaaS)", "prometheus\n(OpenFaaS)", "etcd\n(K8s)", "kube-apiserver\n(K8s)"]
mem_vals = [26.04, 52.03, 7.98, 42.49, 48.60, 203.90]
bar_colors = ["#2563eb", "#f97316", "#16a34a", "#16a34a", "#64748b", "#64748b"]

plt.figure(figsize=(9.5, 4.4))
bars = plt.bar(labels, mem_vals, color=bar_colors, width=0.55)
plt.ylabel("Memory Usage (MB)")
plt.title("Container Memory Footprint in serverless-lab Kind Cluster (crictl stats)")
plt.ylim(0, max(mem_vals) * 1.18)
for b, v in zip(bars, mem_vals):
    plt.text(b.get_x() + b.get_width() / 2, v + 3, f"{v:.1f} MB", ha="center", va="bottom", fontsize=9, fontweight="bold")
plt.grid(True, axis="y", linestyle="--", alpha=0.35)
plt.tight_layout()
plt.savefig("graphs/resource_usage.png", dpi=150)
plt.close()

print("Saved graphs in graphs/:")
for fn in sorted(os.listdir("graphs")):
    print(" - graphs/" + fn)
