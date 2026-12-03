#!/usr/bin/env python3
# plot_results.py — C3: Grafik P50/P95 RTT & Delivery Ratio dari benchmark_results.csv
# Lab-5 Teknologi IoT — Prodi S1 Informatika FT UNIB
#
# Jalankan setelah benchmark selesai:
#   python3 plot_results.py --csv benchmark_results.csv

import argparse
import os

import matplotlib
matplotlib.use("Agg")  # headless (cocok di dalam Docker)
import matplotlib.pyplot as plt
import pandas as pd


SCENARIO_ORDER = [
    "A_baseline_0loss_0ms",
    "B_cellular_5loss_100ms",
    "C_poor_15loss_200ms",
]

PROTOCOL_LABELS = {
    "http_close":     "HTTP Close",
    "http_keepalive": "HTTP Keep-Alive",
    "mqtt_qos0":      "MQTT QoS 0",
    "mqtt_qos1":      "MQTT QoS 1",
    "coap_con":       "CoAP CON",
    "coap_non":       "CoAP NON",
}

COLORS = {
    "http_close":     "#e74c3c",
    "http_keepalive": "#e67e22",
    "mqtt_qos0":      "#3498db",
    "mqtt_qos1":      "#2980b9",
    "coap_con":       "#27ae60",
    "coap_non":       "#2ecc71",
}


def load_data(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    # Normalkan nama skenario jika ada variasi penulisan
    df["label"] = df["label"].str.strip()
    return df


def plot_rtt(df: pd.DataFrame, out_dir: str):
    """Grafik batang P50 vs P95 RTT per skenario (C3a)."""
    protocols = df["protocol"].unique()
    scenarios = [s for s in SCENARIO_ORDER if s in df["label"].values]
    if not scenarios:
        scenarios = df["label"].unique().tolist()

    x = range(len(scenarios))
    width = 0.13
    n_proto = len(protocols)

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.set_title("C3a — Perbandingan P50 vs P95 RTT (ms)\nLab-5 Teknologi IoT UNIB", fontsize=13)

    for i, proto in enumerate(protocols):
        p50_vals, p95_vals = [], []
        for sc in scenarios:
            row = df[(df["protocol"] == proto) & (df["label"] == sc)]
            p50_vals.append(row["p50_ms"].values[0] if not row.empty else 0)
            p95_vals.append(row["p95_ms"].values[0] if not row.empty else 0)

        offset = (i - n_proto / 2) * width + width / 2
        color = COLORS.get(proto, "#888888")
        label = PROTOCOL_LABELS.get(proto, proto)
        bars50 = ax.bar([xi + offset for xi in x], p50_vals, width * 0.9,
                        label=f"{label} P50", color=color, alpha=0.9, edgecolor="white")
        # P95 dengan garis
        for xi, v in zip(x, p95_vals):
            ax.plot(xi + offset, v, marker="^", color=color, markersize=7, zorder=5)

    # Legend manual
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    legend_elements = [Patch(facecolor=COLORS.get(p, "#888"), label=PROTOCOL_LABELS.get(p, p))
                       for p in protocols]
    legend_elements.append(Line2D([0], [0], marker="^", color="gray",
                                  label="P95 RTT (▲ marker)", linestyle="None", markersize=8))
    ax.legend(handles=legend_elements, loc="upper left", fontsize=8, ncol=2)

    ax.set_xticks(list(x))
    ax.set_xticklabels([s.replace("_", "\n") for s in scenarios], fontsize=9)
    ax.set_ylabel("RTT (ms)")
    ax.set_xlabel("Skenario Jaringan")
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    fig.tight_layout()

    out_path = os.path.join(out_dir, "plot_rtt_p50_p95.png")
    fig.savefig(out_path, dpi=150)
    print(f"[PLOT] Grafik RTT disimpan: {out_path}")
    plt.close(fig)


def plot_delivery(df: pd.DataFrame, out_dir: str):
    """Grafik batang Delivery Ratio (%) per skenario (C3b)."""
    protocols = df["protocol"].unique()
    scenarios = [s for s in SCENARIO_ORDER if s in df["label"].values]
    if not scenarios:
        scenarios = df["label"].unique().tolist()

    x = range(len(scenarios))
    width = 0.13
    n_proto = len(protocols)

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.set_title("C3b — Delivery Ratio (%) per Skenario Jaringan\nLab-5 Teknologi IoT UNIB", fontsize=13)

    for i, proto in enumerate(protocols):
        vals = []
        for sc in scenarios:
            row = df[(df["protocol"] == proto) & (df["label"] == sc)]
            vals.append(row["delivery_pct"].values[0] if not row.empty else 0)

        offset = (i - n_proto / 2) * width + width / 2
        color = COLORS.get(proto, "#888888")
        label = PROTOCOL_LABELS.get(proto, proto)
        ax.bar([xi + offset for xi in x], vals, width * 0.9,
               label=label, color=color, alpha=0.9, edgecolor="white")

    ax.set_xticks(list(x))
    ax.set_xticklabels([s.replace("_", "\n") for s in scenarios], fontsize=9)
    ax.set_ylabel("Delivery Ratio (%)")
    ax.set_xlabel("Skenario Jaringan")
    ax.set_ylim(0, 110)
    ax.axhline(100, color="gray", linestyle="--", linewidth=0.8, alpha=0.6)
    ax.legend(loc="lower left", fontsize=8, ncol=2)
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    fig.tight_layout()

    out_path = os.path.join(out_dir, "plot_delivery_ratio.png")
    fig.savefig(out_path, dpi=150)
    print(f"[PLOT] Grafik Delivery Ratio disimpan: {out_path}")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Plot hasil benchmark Lab-5")
    parser.add_argument("--csv", default="benchmark_results.csv")
    parser.add_argument("--out", default=".", help="Direktori output gambar")
    args = parser.parse_args()

    if not os.path.isfile(args.csv):
        print(f"[ERROR] File CSV tidak ditemukan: {args.csv}")
        raise SystemExit(1)

    df = load_data(args.csv)
    print(f"[INFO] {len(df)} baris data dimuat dari {args.csv}")
    print(df.to_string(index=False))

    os.makedirs(args.out, exist_ok=True)
    plot_rtt(df, args.out)
    plot_delivery(df, args.out)
    print("[DONE] Semua grafik tersimpan.")
