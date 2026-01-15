# Chapter 2 Benchmark Results: Complete Analysis
![Status](https://img.shields.io/badge/Status-Active%20Learning-green)
![Chapters](https://img.shields.io/badge/Chapters-2%2F10%20Complete-blue)
![Language](https://img.shields.io/badge/Language-Python%2FMPI-orange)
![License](https://img.shields.io/badge/License-MIT-yellow)

## Executive Summary

**Key Finding:** 1D strip decomposition outperforms 2D block decomposition on my network-bound cluster across 6 out of 7 test cases, with advantages ranging from 1% to 40%.

**Why This Matters:** Challenges conventional MPI wisdom that 2D decomposition is always superior for grid problems.

## Test Configuration

- **Cluster:** 5 nodes (srv-hpc-01 to srv-hpc-05)
- **Processes:** 20 MPI processes distributed across all nodes
- **Network:** 1 GbE internal network (10.10.10.0/24)
- **Solver:** 2D heat equation with Jacobi iteration
- **MPI Distribution:** `--map-by node` for proper multi-node testing

## Complete Performance Results

### Scaling Study Results (300 iterations)

| Grid Size | 1D Throughput | 2D Throughput | 1D Time (s) | 2D Time (s) | 1D Advantage |
|-----------|---------------|---------------|-------------|-------------|--------------|
| 200×200   | 77.45 Mpts/s  | 61.36 Mpts/s  | 0.155       | 0.196       | **+26.2%**   |
| 500×500   | 262.35 Mpts/s | 241.97 Mpts/s | 0.286       | 0.310       | **+8.4%**    |
| 1000×1000 | 314.31 Mpts/s | 288.21 Mpts/s | 0.954       | 1.041       | **+9.1%**    |
| 2000×2000 | 237.36 Mpts/s | 169.21 Mpts/s | 5.056       | 7.092       | **+40.3%**   |

### Boundary Investigation (100 iterations)

| Grid Size | 1D Msg Size | 1D Throughput | 2D Msg Size | 2D Throughput | Winner       |
|-----------|-------------|---------------|-------------|---------------|--------------|
| 2000×2000 | 15.6 KB     | 200.21 Mpts/s | 7.2 KB      | 187.25 Mpts/s | **1D (+7%)** |
| 4000×4000 | 31.2 KB     | 123.92 Mpts/s | 14.4 KB     | 120.02 Mpts/s | **1D (+3%)** |
| 6000×6000 | 46.8 KB     | 125.59 Mpts/s | 21.6 KB     | 127.02 Mpts/s | **2D (+1%)** |
| 8000×8000 | 62.5 KB     | 125.39 Mpts/s | 28.8 KB     | 124.31 Mpts/s | **1D (+1%)** |

## Key Insights from Data

### 1. Latency Dominates Over Message Size
```
Estimated latency cost per iteration:
1D: 2 messages × 112 μs = 224 μs
2D: 4 messages × 112 μs = 448 μs

2D pays 100% more latency penalty for smaller messages
```

### 2. Performance Sweet Spots
- **1D excels:** Small to medium grids (200² to 4000²)
- **Performance gap largest:** 2000×2000 grid (+40% advantage)
- **2D only wins:** 6000×6000 grid (marginal +1%)

### 3. Network vs Theory Trade-off
- **Theory predicts:** 2D sends 2.2x less data → should win
- **Network reality:** High latency makes message count more important
- **Result:** Fewer large messages beat more small messages

## Conclusion

This systematic benchmarking revealed that **empirical testing beats theoretical predictions**. While 2D decomposition should theoretically win due to better surface-to-volume ratios, my high-latency network makes the latency overhead of additional messages more important than the message size reduction.

**Key lesson:** Algorithm performance is fundamentally hardware-dependent. What works on low-latency supercomputers may not work on commodity cluster hardware.
