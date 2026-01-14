#!/usr/bin/env python3
"""
Results Analysis and Visualization
Chapter 1: MPI Communication Patterns

This script analyzes benchmark results and generates visualizations.
Run after completing the benchmark suite.

Usage: python analysis/plot_results.py
"""

import json
import os
from pathlib import Path

# Try to import matplotlib, provide guidance if not available
try:
    import matplotlib.pyplot as plt
    import matplotlib
    matplotlib.use('Agg')  # Non-interactive backend for saving files
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False
    print("Note: matplotlib not available. Text analysis only.")

import numpy as np
from datetime import datetime

RESULTS_DIR = Path(__file__).parent.parent / 'results'


def load_json_results(pattern):
    """Load all JSON files matching pattern."""
    results = {}
    for f in RESULTS_DIR.glob(pattern):
        with open(f) as fp:
            data = json.load(fp)
            # Extract np count from filename if present
            if 'np' in f.stem:
                np_count = int(f.stem.split('np')[1].split('_')[0])
                results[np_count] = data
            else:
                results['default'] = data
    return results


def analyze_p2p_results():
    """Analyze point-to-point benchmark results."""
    print("\n" + "=" * 60)
    print("POINT-TO-POINT ANALYSIS")
    print("=" * 60)
    
    p2p_file = RESULTS_DIR / 'p2p_results.json'
    if not p2p_file.exists():
        print("No p2p_results.json found. Run benchmark_p2p.py first.")
        return None
    
    with open(p2p_file) as f:
        data = json.load(f)
    
    # Extract key metrics
    latency = data.get('latency', {})
    bandwidth = data.get('bandwidth', {})
    
    # Zero-byte latency
    zero_lat = latency.get('0', {}).get('blocking_us', 0)
    print(f"\nZero-byte latency: {zero_lat:.2f} μs")
    
    # Compare blocking vs non-blocking
    print("\nBlocking vs Non-blocking latency:")
    print(f"{'Size':>10} {'Blocking':>12} {'Non-block':>12} {'Sendrecv':>12}")
    print("-" * 50)
    for size in ['0', '64', '1024']:
        if size in latency:
            b = latency[size].get('blocking_us', 0)
            nb = latency[size].get('nonblocking_us', 0)
            sr = latency[size].get('sendrecv_us', 0)
            print(f"{size:>10} {b:>12.2f} {nb:>12.2f} {sr:>12.2f}")
    
    # Peak bandwidth
    if bandwidth:
        max_bw = max(v.get('bandwidth_gbps', 0) for v in bandwidth.values())
        max_bw_size = max(bandwidth.keys(), 
                         key=lambda k: bandwidth[k].get('bandwidth_gbps', 0))
        print(f"\nPeak bandwidth: {max_bw:.4f} GB/s at {int(max_bw_size)/1048576:.0f} MB")
    
    # Estimate half-bandwidth point
    if bandwidth and max_bw > 0:
        half_bw_target = max_bw / 2
        half_bw_size = None
        for size in sorted(bandwidth.keys(), key=int):
            if bandwidth[size].get('bandwidth_gbps', 0) >= half_bw_target:
                half_bw_size = int(size)
                break
        if half_bw_size:
            print(f"Half-bandwidth point: ~{half_bw_size} bytes")
    
    return data


def analyze_collective_results():
    """Analyze collective operation benchmark results."""
    print("\n" + "=" * 60)
    print("COLLECTIVE OPERATIONS ANALYSIS")
    print("=" * 60)
    
    results = load_json_results('collective_results_np*.json')
    
    if not results:
        print("No collective results found. Run benchmark_collective.py first.")
        return None
    
    # Barrier scaling
    print("\nBarrier latency scaling:")
    print(f"{'Processes':>10} {'Latency (μs)':>15}")
    print("-" * 28)
    
    barrier_data = []
    for np_count in sorted(results.keys()):
        data = results[np_count]
        if 'operations' in data and 'barrier' in data['operations']:
            lat = data['operations']['barrier'].get('latency_us', 0)
            print(f"{np_count:>10} {lat:>15.2f}")
            barrier_data.append((np_count, lat))
    
    # Allreduce scaling
    print("\nAllreduce scaling (64KB message):")
    print(f"{'Processes':>10} {'Latency (μs)':>15} {'Bandwidth (GB/s)':>18}")
    print("-" * 46)
    
    allreduce_data = []
    test_size = '65536'
    for np_count in sorted(results.keys()):
        data = results[np_count]
        if 'operations' in data and 'allreduce' in data['operations']:
            ar = data['operations']['allreduce'].get(test_size, {})
            lat = ar.get('latency_us', 0)
            bw = ar.get('bandwidth_gbps', 0)
            if lat > 0:
                print(f"{np_count:>10} {lat:>15.2f} {bw:>18.4f}")
                allreduce_data.append((np_count, lat, bw))
    
    return results


def analyze_scaling():
    """Analyze scaling behavior from combined benchmarks."""
    print("\n" + "=" * 60)
    print("SCALING ANALYSIS")
    print("=" * 60)
    
    results = load_json_results('benchmark_np*.json')
    
    if not results:
        print("No scaling results found. Run benchmark_all.py first.")
        return None
    
    # Extract scaling data
    scaling_data = {}
    for np_count in sorted(results.keys()):
        if isinstance(np_count, int):
            data = results[np_count]
            if 'scaling' in data and 'allreduce' in data['scaling']:
                scaling_data[np_count] = data['scaling']['allreduce']
    
    if scaling_data:
        print("\nAllreduce Scaling (1MB message):")
        print(f"{'Processes':>10} {'Latency (μs)':>15} {'vs 2 proc':>12}")
        print("-" * 40)
        
        test_size = '1048576'  # 1MB
        base_lat = None
        
        for np_count in sorted(scaling_data.keys()):
            if test_size in scaling_data[np_count]:
                lat = scaling_data[np_count][test_size].get('latency_us', 0)
                if base_lat is None:
                    base_lat = lat
                ratio = lat / base_lat if base_lat > 0 else 0
                print(f"{np_count:>10} {lat:>15.2f} {ratio:>12.2f}x")
    
    return results


def generate_plots(p2p_data, collective_data, scaling_data):
    """Generate visualization plots."""
    if not HAS_MATPLOTLIB:
        print("\nSkipping plots (matplotlib not available)")
        print("Install with: pip install matplotlib")
        return
    
    print("\n" + "=" * 60)
    print("GENERATING PLOTS")
    print("=" * 60)
    
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    # Plot 1: P2P Bandwidth vs Message Size
    if p2p_data and 'bandwidth' in p2p_data:
        ax = axes[0, 0]
        bw = p2p_data['bandwidth']
        sizes = [int(k) for k in bw.keys()]
        bandwidths = [bw[str(s)].get('bandwidth_gbps', 0) for s in sizes]
        
        ax.semilogx(sizes, bandwidths, 'b-o', linewidth=2, markersize=6)
        ax.set_xlabel('Message Size (bytes)')
        ax.set_ylabel('Bandwidth (GB/s)')
        ax.set_title('Point-to-Point Bandwidth')
        ax.grid(True, alpha=0.3)
        ax.set_xlim([1, max(sizes) * 1.5])
    
    # Plot 2: P2P Latency vs Message Size
    if p2p_data and 'bandwidth' in p2p_data:
        ax = axes[0, 1]
        bw = p2p_data['bandwidth']
        sizes = [int(k) for k in bw.keys() if int(k) > 0]
        latencies = [bw[str(s)].get('latency_us', 0) for s in sizes]
        
        ax.loglog(sizes, latencies, 'r-o', linewidth=2, markersize=6)
        ax.set_xlabel('Message Size (bytes)')
        ax.set_ylabel('Latency (μs)')
        ax.set_title('Point-to-Point Latency')
        ax.grid(True, alpha=0.3)
    
    # Plot 3: Barrier Scaling
    if collective_data:
        ax = axes[1, 0]
        np_counts = []
        barrier_lats = []
        
        for np_count in sorted(collective_data.keys()):
            if isinstance(np_count, int):
                data = collective_data[np_count]
                if 'operations' in data and 'barrier' in data['operations']:
                    lat = data['operations']['barrier'].get('latency_us', 0)
                    np_counts.append(np_count)
                    barrier_lats.append(lat)
        
        if np_counts:
            ax.plot(np_counts, barrier_lats, 'g-s', linewidth=2, markersize=8)
            ax.set_xlabel('Number of Processes')
            ax.set_ylabel('Barrier Latency (μs)')
            ax.set_title('Barrier Scaling')
            ax.grid(True, alpha=0.3)
    
    # Plot 4: Allreduce Scaling
    if collective_data:
        ax = axes[1, 1]
        test_size = '65536'
        np_counts = []
        ar_lats = []
        
        for np_count in sorted(collective_data.keys()):
            if isinstance(np_count, int):
                data = collective_data[np_count]
                if 'operations' in data and 'allreduce' in data['operations']:
                    ar = data['operations']['allreduce'].get(test_size, {})
                    lat = ar.get('latency_us', 0)
                    if lat > 0:
                        np_counts.append(np_count)
                        ar_lats.append(lat)
        
        if np_counts:
            ax.plot(np_counts, ar_lats, 'm-^', linewidth=2, markersize=8)
            ax.set_xlabel('Number of Processes')
            ax.set_ylabel('Allreduce Latency (μs)')
            ax.set_title(f'Allreduce Scaling ({test_size} bytes)')
            ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    plot_file = RESULTS_DIR / 'benchmark_analysis.png'
    plt.savefig(plot_file, dpi=150, bbox_inches='tight')
    print(f"Saved plot to: {plot_file}")
    
    plt.close()


def generate_report():
    """Generate a text summary report."""
    report_lines = [
        "=" * 70,
        "MPI COMMUNICATION BENCHMARK REPORT",
        "=" * 70,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]
    
    # P2P summary
    p2p_file = RESULTS_DIR / 'p2p_results.json'
    if p2p_file.exists():
        with open(p2p_file) as f:
            p2p = json.load(f)
        
        report_lines.extend([
            "POINT-TO-POINT SUMMARY",
            "-" * 40,
        ])
        
        if 'latency' in p2p:
            zero_lat = p2p['latency'].get('0', {}).get('blocking_us', 'N/A')
            report_lines.append(f"Zero-byte latency: {zero_lat} μs")
        
        if 'bandwidth' in p2p:
            max_bw = max(v.get('bandwidth_gbps', 0) for v in p2p['bandwidth'].values())
            report_lines.append(f"Peak bandwidth: {max_bw:.4f} GB/s")
        
        report_lines.append("")
    
    # Scaling summary
    collective = load_json_results('collective_results_np*.json')
    if collective:
        report_lines.extend([
            "SCALING SUMMARY",
            "-" * 40,
        ])
        
        # Min and max barrier times
        barrier_times = []
        for np_count, data in collective.items():
            if isinstance(np_count, int) and 'operations' in data:
                if 'barrier' in data['operations']:
                    barrier_times.append(
                        (np_count, data['operations']['barrier'].get('latency_us', 0))
                    )
        
        if barrier_times:
            min_np, min_lat = min(barrier_times, key=lambda x: x[1])
            max_np, max_lat = max(barrier_times, key=lambda x: x[1])
            report_lines.append(f"Barrier: {min_lat:.2f} μs ({min_np}p) to {max_lat:.2f} μs ({max_np}p)")
        
        report_lines.append("")
    
    # Write report
    report_file = RESULTS_DIR / 'benchmark_report.txt'
    with open(report_file, 'w') as f:
        f.write('\n'.join(report_lines))
    
    print(f"\nReport saved to: {report_file}")
    
    # Also print to console
    for line in report_lines:
        print(line)


def main():
    print("=" * 60)
    print("MPI BENCHMARK RESULTS ANALYSIS")
    print("=" * 60)
    print(f"Results directory: {RESULTS_DIR}")
    
    # Check for results
    json_files = list(RESULTS_DIR.glob('*.json'))
    if not json_files:
        print("\nNo results found. Run the benchmarks first:")
        print("  ./run_benchmarks.sh")
        print("  or")
        print("  mpirun -np 2 python benchmark_p2p.py")
        print("  mpirun -np 4 python benchmark_collective.py")
        return
    
    print(f"Found {len(json_files)} result files")
    
    # Run analysis
    p2p_data = analyze_p2p_results()
    collective_data = analyze_collective_results()
    scaling_data = analyze_scaling()
    
    # Generate plots
    generate_plots(p2p_data, collective_data, scaling_data)
    
    # Generate text report
    generate_report()
    
    print("\n" + "=" * 60)
    print("ANALYSIS COMPLETE")
    print("=" * 60)


if __name__ == '__main__':
    main()
