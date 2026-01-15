# Chapter 2: The Surprising Truth About Domain Decomposition
![Status](https://img.shields.io/badge/Status-Active%20Learning-green)
![Chapters](https://img.shields.io/badge/Chapters-2%2F10%20Complete-blue)
![Language](https://img.shields.io/badge/Language-Python%2FMPI-orange)
![License](https://img.shields.io/badge/License-MIT-yellow)

![Chapter 2 Benchmark Results: Complete Analysis](results/RESULTS.md)

![Chapter 2 Benchmark Results Analysis](results/ANALYSIS.md)

## What I Discovered (Spoiler: Theory Was Wrong!)

After implementing a complete 2D heat equation solver and running systematic benchmarks, I made a surprising discovery that challenges conventional MPI wisdom: **1D strip decomposition consistently outperformed 2D block decomposition** on my network-bound cluster.

This contradicts the theoretical prediction that 2D should win due to better surface-to-volume ratios, but makes perfect sense when you understand my cluster's network characteristics.

![Chapter 2 Key Finding](results/chapter2_key_insight.png)

## The Problem I Solved

I implemented a 2D heat equation solver for the steady-state problem:
![Chapter 2 Two-dimensional Laplace equation](results/2d_laplas.png)

**Boundary conditions:**
- Top edge: u = 100 (hot)
- Bottom, left, right edges: u = 0 (cold)

**Method:** Jacobi iteration with 5-point stencil until convergence

## My Implementation

| File                   | What It Does                                                  |
|------------------------|---------------------------------------------------------------|
| decomposition.py       | Domain decomposition utilities with MPI Cartesian topology    |
| heat2d_solver.py       | Complete heat equation solver supporting both strategies      |
| run.sh                 | Basic benchmark runner with various test configurations       |
| run_extended.sh        | Extended benchmarks for finding performance boundaries        |

## The Two Strategies I Compared

### 1D Strip Decomposition (The Winner!)
```
┌─────────────────────────────────┐
│         Rank 0 (2 neighbors)    │ 
├─────────────────────────────────┤
│         Rank 1 (2 neighbors)    │
├─────────────────────────────────┤
│              ...                │
└─────────────────────────────────┘
```
- **2 messages per iteration**
- **Larger message sizes**
- **Lower latency overhead**

### 2D Block Decomposition
```
┌──────┬──────┬──────┬──────┐
│  R0  │  R1  │  R2  │  R3  │ ← 4 neighbors each
├──────┼──────┼──────┼──────┤
│  R4  │  R5  │  R6  │  R7  │
└──────┴──────┴──────┴──────┘
```
- **4 messages per iteration**  
- **Smaller message sizes**
- **Higher latency overhead**

## My Benchmark Results

![Comprehensive Analysis](results/chapter2_domain_decomposition_analysis.png)

### Performance Summary

| Grid Size | 1D Throughput | 2D Throughput | **1D Advantage** |
|-----------|---------------|---------------|------------------|
| 200×200   | 77.5 Mpts/s   | 61.4 Mpts/s   | **+26%**         |
| 500×500   | 262.4 Mpts/s  | 242.0 Mpts/s  | **+8%**          |
| 1000×1000 | 314.3 Mpts/s  | 288.2 Mpts/s  | **+9%**          |
| 2000×2000 | 237.4 Mpts/s  | 169.2 Mpts/s  | **+40%**         |
| 4000×4000 | 123.9 Mpts/s  | 120.0 Mpts/s  | **+3%**          |
| 6000×6000 | 125.6 Mpts/s  | 127.0 Mpts/s  | -1%              |
| 8000×8000 | 125.4 Mpts/s  | 124.3 Mpts/s  | **+1%**          |

**Bottom line:** 1D wins across 6 out of 7 test cases, sometimes by huge margins (40%!).

## Why 1D Wins on My Cluster

### The Network Reality Check
From Chapter 1, I learned my cluster has:
- **High latency**: 112 μs inter-node communication
- **Message setup cost dominates** for moderate message sizes
- **Latency-bound performance** rather than bandwidth-bound

### The Communication Pattern Analysis
```
1D Decomposition: 2 messages × 112 μs = 224 μs latency overhead
2D Decomposition: 4 messages × 112 μs = 448 μs latency overhead
```

**2D pays 2x the latency penalty** for smaller messages that don't provide enough benefit on my 1 GbE network.

### Message Size vs Message Count Trade-off
- **1D approach**: Fewer, larger messages (8-128 KB) 
- **2D approach**: More, smaller messages (3.6-57.6 KB)
- **My network**: Prefers fewer messages over smaller messages

## What I Learned About Algorithm Design

### My Original Assumptions (Wrong!):
"Smaller messages are always better"  
"2D decomposition reduces communication"  
"Theory predicts practice"

### What Actually Works on My Cluster:
**Minimize message count** over message size  
**Account for network latency characteristics**  
**Measure everything** - don't trust theory alone  
**Algorithm choice is hardware-specific**

## Updated Algorithm Guidelines

### For Network-Bound Clusters Like Mine:
1. **Prefer 1D decomposition** for grid-based problems
2. **Minimize number of message exchanges**
3. **Accept slightly larger messages** to reduce latency overhead
4. **Focus on computation/communication overlap**

### When 2D Might Still Win:
- **Low-latency networks** (InfiniBand, high-speed interconnects)
- **Very large problems** where both approaches plateau
- **Bandwidth-limited** rather than latency-limited scenarios

## How to Reproduce My Results

```bash
# Quick comparison test
./run.sh compare

# Extended boundary analysis  
./run_extended.sh boundary

# Complete benchmark suite
./run_extended.sh full

# Scaling study
./run_extended.sh scaling
```

## Files and Data

- `RESULTS.md`: Complete benchmark tables with detailed analysis
- `ANALYSIS.md`: Deep-dive into why 1D wins on network-bound clusters
- `chapter2_*.png`: Performance visualizations
- `results/`: Raw benchmark data files

## The Big Lesson

**Empirical testing beats theoretical predictions every time.** 

I built this solver expecting to prove that 2D decomposition is superior. Instead, I discovered that my specific hardware characteristics (high-latency 1 GbE network) actually favor the "inferior" 1D approach.

This is exactly why I'm doing hands-on learning with real hardware instead of just reading textbooks. The cluster taught me something no theory could.

**Status: Chapter 2 COMPLETE** 

*Key insight: Your network characteristics determine which algorithms work best - not textbook theory.*

## Files

| File                   | Description                                      |
|------------------------|--------------------------------------------------|
| decomposition.py       | Domain decomposition utilities and halo exchange |
| heat2d_solver.py       | Main 2D heat equation solver                     |
| run.sh                 | Basic benchmark runner                           |
| run_extended.sh        | Extended benchmarks for large grids              |
| RESULTS.md             | Benchmark results and analysis                   |

## Quick Start

```bash
# Make scripts executable
chmod +x run.sh run_extended.sh

# Quick test (4 processes, small grid)
./run.sh test

# Compare 1D vs 2D on 500x500 grid
./run.sh compare

# Test large grids
./run_extended.sh xlarge
./run_extended.sh huge
```

## Results Summary

### Performance Comparison (20 processes)

| Grid Size | 1D Throughput | 2D Throughput | Winner    |
|-----------|---------------|---------------|-----------|
| 500x500   | 266 Mpts/s    | 311 Mpts/s    | 2D (+17%) |
| 1000x1000 | 244 Mpts/s    | 248 Mpts/s    | 2D (+2%)  |
| 2000x2000 | 360 Mpts/s    | 373 Mpts/s    | 2D (+4%)  |
| 4000x4000 | 121 Mpts/s    | 132 Mpts/s    | 2D (+9%)  |
| 6000x6000 | 131 Mpts/s    | 146 Mpts/s    | 2D (+12%) |
| 8000x8000 | 167 Mpts/s    | 169 Mpts/s    | 2D (+1%)  |

### 64KB Boundary Effect

At 4000x4000 grid, 1D message size hits 64 KB and throughput drops 66%:

```
2000x2000: 1D = 360 Mpts/s (msg: 32 KB)
4000x4000: 1D = 121 Mpts/s (msg: 64 KB)  <-- 66% drop!
```

This confirms the TCP buffer boundary issue discovered in Chapter 1.

## Key Findings

1. **2D decomposition wins for all tested grid sizes**
2. **Smaller messages outweigh the cost of more neighbors**
3. **64KB TCP boundary causes major performance drop for 1D**
4. **2D keeps messages under the danger zone longer**

## Recommendations

- Use 2D decomposition for production code
- Keep message sizes under 64 KB when possible
- For very large grids (8000+), both decompositions hit the boundary

## What I Learned

- How to implement MPI Cartesian topology
- Ghost cell (halo) exchange patterns
- Trade-offs between message size and message count
- Importance of matching decomposition to network characteristics

## Next Steps

- Chapter 3: Advanced MPI Features (derived datatypes, topology optimization)
- Implement non-blocking halo exchange for computation overlap
