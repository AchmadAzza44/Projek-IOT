#!/usr/bin/env python3
"""
Plot benchmark results
Lab-5 Minggu 7
"""

import pandas as pd
import matplotlib.pyplot as plt
import argparse
import os


def plot_results(csv_file: str = "benchmark_results.csv", output_dir: str = "."):
    """Generate comparison plots from benchmark CSV"""
    
    if not os.path.exists(csv_file):
        print(f"Error: {csv_file} not found")
        return
    
    df = pd.read_csv(csv_file)
    
    scenarios = df['scenario'].unique()
    protocols = df['protocol'].unique()
    
    print(f"\nData loaded: {len(df)} rows")
    print(f"Scenarios: {list(scenarios)}")
    print(f"Protocols: {list(protocols)}")
    
    plt.style.use('seaborn-v0_8-whitegrid')
    
    # PLOT 1: P50 vs P95 RTT
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    
    ax1 = axes[0]
    for scenario in scenarios:
        data = df[df['scenario'] == scenario]
        ax1.bar(data['protocol'], data['p50_ms'], label=scenario, alpha=0.8)
    ax1.set_xlabel('Protocol')
    ax1.set_ylabel('P50 RTT (ms)')
    ax1.set_title('P50 RTT Comparison by Scenario')
    ax1.legend(title='Scenario', bbox_to_anchor=(1.02, 1), loc='upper left')
    ax1.tick_params(axis='x', rotation=45)
    
    ax2 = axes[1]
    for scenario in scenarios:
        data = df[df['scenario'] == scenario]
        ax2.bar(data['protocol'], data['p95_ms'], label=scenario, alpha=0.8)
    ax2.set_xlabel('Protocol')
    ax2.set_ylabel('P95 RTT (ms)')
    ax2.set_title('P95 RTT Comparison by Scenario')
    ax2.legend(title='Scenario', bbox_to_anchor=(1.02, 1), loc='upper left')
    ax2.tick_params(axis='x', rotation=45)
    
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'plot_rtt_comparison.png'), dpi=150, bbox_inches='tight')
    print(f"Saved: plot_rtt_comparison.png")
    
    # PLOT 2: Delivery Ratio
    fig, ax = plt.subplots(figsize=(12, 6))
    
    x = range(len(protocols))
    width = 0.25
    
    for i, scenario in enumerate(scenarios):
        data = df[df['scenario'] == scenario]
        values = [data[data['protocol'] == p]['delivery_pct'].values[0] 
                  if p in data['protocol'].values else 0 for p in protocols]
        ax.bar([xi + i*width for xi in x], values, width, label=scenario, alpha=0.8)
    
    ax.set_xlabel('Protocol')
    ax.set_ylabel('Delivery Ratio (%)')
    ax.set_title('Delivery Ratio Comparison by Scenario')
    ax.set_xticks([xi + width for xi in x])
    ax.set_xticklabels(protocols, rotation=45, ha='right')
    ax.legend(title='Scenario')
    ax.set_ylim(0, 105)
    
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'plot_delivery_ratio.png'), dpi=150, bbox_inches='tight')
    print(f"Saved: plot_delivery_ratio.png")
    
    # PLOT 3: Combined
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    ax = axes[0, 0]
    for scenario in scenarios:
        data = df[df['scenario'] == scenario]
        ax.bar(data['protocol'], data['mean_ms'], label=scenario, alpha=0.8)
    ax.set_xlabel('Protocol')
    ax.set_ylabel('Mean RTT (ms)')
    ax.set_title('Mean RTT Comparison')
    ax.legend(title='Scenario')
    ax.tick_params(axis='x', rotation=45)
    
    ax = axes[0, 1]
    for scenario in scenarios:
        data = df[df['scenario'] == scenario]
        ax.bar(data['protocol'], data['p50_ms'], label=scenario, alpha=0.8)
    ax.set_xlabel('Protocol')
    ax.set_ylabel('P50 RTT (ms)')
    ax.set_title('P50 RTT Comparison')
    ax.legend(title='Scenario')
    ax.tick_params(axis='x', rotation=45)
    
    ax = axes[1, 0]
    for scenario in scenarios:
        data = df[df['scenario'] == scenario]
        ax.bar(data['protocol'], data['p95_ms'], label=scenario, alpha=0.8)
    ax.set_xlabel('Protocol')
    ax.set_ylabel('P95 RTT (ms)')
    ax.set_title('P95 RTT Comparison')
    ax.legend(title='Scenario')
    ax.tick_params(axis='x', rotation=45)
    
    ax = axes[1, 1]
    for scenario in scenarios:
        data = df[df['scenario'] == scenario]
        ax.bar(data['protocol'], data['delivery_pct'], label=scenario, alpha=0.8)
    ax.set_xlabel('Protocol')
    ax.set_ylabel('Delivery Ratio (%)')
    ax.set_title('Delivery Ratio Comparison')
    ax.legend(title='Scenario')
    ax.tick_params(axis='x', rotation=45)
    ax.set_ylim(0, 105)
    
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'plot_combined.png'), dpi=150, bbox_inches='tight')
    print(f"Saved: plot_combined.png")
    
    plt.show()
    
    print("\n" + "="*80)
    print("BENCHMARK SUMMARY TABLE")
    print("="*80)
    summary = df.groupby('scenario').agg({
        'delivery_pct': ['mean', 'min', 'max'],
        'p50_ms': ['mean', 'min', 'max'],
        'p95_ms': ['mean', 'min', 'max']
    }).round(2)
    print(summary)
    print("="*80)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Plot benchmark results")
    parser.add_argument("--csv", default="benchmark_results.csv", help="CSV file path")
    parser.add_argument("--output", default=".", help="Output directory for plots")
    
    args = parser.parse_args()
    plot_results(args.csv, args.output)
