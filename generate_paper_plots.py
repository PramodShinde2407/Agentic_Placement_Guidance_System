# generate_paper_plots.py
import json
import numpy as np
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 8.5,
    "figure.dpi": 300
})

with open("rag_benchmark_results.json") as f:
    rag_data = json.load(f)

with open("hybrid_benchmark_results.json") as f:
    hyb_data = json.load(f)

rag_sum = rag_data["summary"]
hyb_sum = hyb_data["summary"]

# --- FIGURE 1: Semantic Cache Latency Reduction (Miss vs. Hit) ---
fig, ax = plt.subplots(figsize=(5.4, 3.6))
categories = ["Cold RAG + Rerank\n(Cache Miss)", "Semantic Cache\n(Cache Hit)"]
means = [rag_sum["T_miss_Mean (s)"], rag_sum["T_hit_Mean (s)"]]
bars = ax.bar(categories, means, color=["#2b6cb0", "#2f855a"], width=0.42, edgecolor="black")

ax.set_ylabel("Mean End-to-End Latency (s)")
ax.set_title("Semantic Caching Latency Reduction (FAISS + Gemini-2.5-Flash)")
ax.set_ylim(0, max(means) * 1.28)
ax.grid(axis="y", linestyle="--", alpha=0.5)

for bar, val in zip(bars, means):
    ax.text(bar.get_x() + bar.get_width() / 2, val + 0.03, f"{val:.4f} s", ha="center", fontweight="bold")

plt.tight_layout()
plt.savefig("fig1_cache_latency.png", dpi=300)
plt.close()

# --- FIGURE 2: Ablation Comparison (Baseline vs. Schema-Aware Single-Pass Hybrid Agent) ---
fig, ax = plt.subplots(figsize=(6.4, 3.8))
labels = [
    "Tool Routing\n(TSA)",
    "SQL Syntactic\nValidity",
    "SQL Execution\nAccuracy (EX)",
    "End-to-End\nAnswer Acc."
]
baseline_vals = [94.44, 91.67, 41.67, 50.00]
optimized_vals = [
    hyb_sum["Tool_Selection_Accuracy_TSA (%)"],
    hyb_sum["SQL_Syntactic_Execution_Rate (%)"],
    hyb_sum["SQL_Execution_Accuracy_EX (%)"],
    hyb_sum["End_to_End_Answer_Accuracy (%)"]
]

x = np.arange(len(labels))
width = 0.35
b1 = ax.bar(x - width / 2, baseline_vals, width, label="Baseline (No FK Introspection)", color="#a0aec0", edgecolor="black")
b2 = ax.bar(x + width / 2, optimized_vals, width, label="Proposed Schema-Aware Agent", color="#2b6cb0", edgecolor="black")

ax.set_ylabel("Accuracy (%)")
ax.set_title("Impact of Live FK Schema Introspection on Agentic Accuracy")
ax.set_xticks(x)
ax.set_xticklabels(labels)
ax.set_ylim(0, 118)
ax.legend(loc="upper right")
ax.grid(axis="y", linestyle="--", alpha=0.5)

for bar in b1:
    h = bar.get_height()
    ax.text(bar.get_x() + bar.get_width() / 2, h + 1.8, f"{h:.1f}%", ha="center", fontsize=8)
for bar in b2:
    h = bar.get_height()
    ax.text(bar.get_x() + bar.get_width() / 2, h + 1.8, f"{h:.1f}%", ha="center", fontsize=8, fontweight="bold")

plt.tight_layout()
plt.savefig("fig2_agent_ablation.png", dpi=300)
plt.close()

# --- FIGURE 3: Mean Latency by Agent Execution Path ---
fig, ax = plt.subplots(figsize=(5.6, 3.6))
paths = ["SQL_TOOL\n(Relational)", "RAG_TOOL\n(Unstructured)", "HYBRID_TOOL\n(Single-Pass Fusion)"]
path_lats = [
    hyb_sum["Mean_Latency_SQL_Tool (s)"],
    hyb_sum["Mean_Latency_RAG_Tool (s)"],
    hyb_sum["Mean_Latency_Hybrid_Tool (s)"]
]
bars = ax.bar(paths, path_lats, color=["#319795", "#3182ce", "#805ad5"], width=0.45, edgecolor="black")

ax.set_ylabel("Mean Response Latency (s)")
ax.set_title("End-to-End Latency Across Agentic Routing Paths")
ax.set_ylim(0, max(path_lats) * 1.25)
ax.grid(axis="y", linestyle="--", alpha=0.5)

for bar, val in zip(bars, path_lats):
    ax.text(bar.get_x() + bar.get_width() / 2, val + 0.35, f"{val:.2f} s", ha="center", fontweight="bold")

plt.tight_layout()
plt.savefig("fig3_routing_latency.png", dpi=300)
plt.close()

print("Generated fig1_cache_latency.png, fig2_agent_ablation.png, and fig3_routing_latency.png (300 DPI).")