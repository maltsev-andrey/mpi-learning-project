# My MPI Learning Journey: From Basics to Hybrid GPU Computing
![Status](https://img.shields.io/badge/Status-Active%20Learning-green)
![Chapters](https://img.shields.io/badge/Chapters-2%2F10%20Complete-blue)
![Language](https://img.shields.io/badge/Language-Python%2FMPI-orange)
![License](https://img.shields.io/badge/License-MIT-yellow)

This project documents my hands-on learning experience with MPI (Message Passing Interface) parallel computing on my home-built HPC cluster. I'm systematically working through 10 chapters, from basic communication patterns to advanced hybrid CPU+GPU computing.

## My Cluster Setup

I built a 5-node cluster for learning parallel computing:
- **Nodes**: srv-hpc-01 through srv-hpc-05 (Red Hat Enterprise Linux 9.5)
- **Network**: 1 GbE internal network (10.10.10.0/24)
- **Cores**: 54 CPU cores total across all nodes
- **GPU**: Tesla P100 on srv-tesla-bme (for future hybrid computing)
- **Management**: Ansible automation for cluster configuration

## Learning Progress
| Chapter                                         | Topic                 | Status   | Key Achievement                                        |
|-------------------------------------------------|-----------------------|----------|--------------------------------------------------------|
| [Chapter 1](chapter-01-communication-patterns/README.md/) | Communication Patterns| Complete | Discovered my cluster is network-bound (112μs latency) |
| [Chapter 2](chapter-02-domain-decomposition/README.md)   | Domain Decomposition  | Complete | 2D decomposition beats 1D, achieved 373 Mpts/s         |
| Chapter 3                                       | Advanced MPI Features | Planned  | Derived datatypes, topology optimization               |
| Chapter 4                                       | Performance Analysis  | Planned  | Profiling tools, bottleneck identification             |
| Chapter 5                                       | Iterative Solvers     | Planned  | CG, GMRES, multigrid methods                           |
| Chapter 6                                       | N-Body Simulations    | Planned  | Particle methods, tree algorithms                      |
| Chapter 7                                       | Time-Stepping Methods | Planned  | Explicit/implicit schemes                              |
| Chapter 8                                       | GPU-Aware MPI         | Planned  | CUDA-aware MPI, memory management                      |
| Chapter 9                                       | Multi-Node GPU Comm   | Planned  | NCCL, GPU-direct communication                         |
| Chapter 10                                      | Hybrid Patterns       | Planned  | Production-ready CPU+GPU applications                  |

## What I've Learned So Far

### Chapter 1: My Network is the Bottleneck
I benchmarked all MPI operations and discovered my 1 GbE network creates a **73x latency penalty** compared to shared memory. This explains why certain algorithms work better than others on my cluster.

**Key findings:**
- Inter-node latency: 112.6 μs (vs 1.55 μs intra-node)
- 64KB TCP boundary causes 10-15x slowdowns
- Medium-size Allreduce (64B-1KB) has catastrophic 300x penalty

### Chapter 2: Domain Decomposition Works Great
I implemented a 2D heat equation solver comparing 1D vs 2D decomposition. **2D consistently outperformed 1D** across all grid sizes, achieving 373 million points per second on a 2000×2000 grid.

**Key findings:**
- 2D sends 2.2x less data than 1D (matches theory)
- When 1D hit the 64KB boundary, throughput dropped 66%
- My network limitations favor algorithms with small messages

## My Development Approach

I follow a systematic methodology:
- **One chapter at a time** - no jumping ahead
- **Hands-on implementation** - every concept gets coded and tested
- **Comprehensive benchmarking** - measure everything, trust nothing
- **First-person documentation** - "I implemented" not "we implemented"
- **GitHub ready** - professional documentation for sharing

## Repository Structure

```
mpi-learning-project/
├── README.md                           # This overview file
├── chapter-01-communication-patterns/   
│   ├── README.md                       # Detailed Chapter 1 documentation
│   ├── benchmark_*.py                  # MPI communication benchmarks
│   └── results/                        # Benchmark data and analysis
├── chapter-02-domain-decomposition/
│   ├── README.md                       # Detailed Chapter 2 documentation  
│   ├── heat2d_solver.py                # 2D heat equation implementation
│   └── results/                        # Performance comparison data
└── [future chapters...]
```

## How to Use This Project

**If you want to learn MPI:**
1. Read this overview
2. Follow the chapters in order
3. Each chapter has detailed documentation with theory, implementation, and results
4. All code is runnable - adapt the hostfiles to your cluster

**If you want to run benchmarks:**
```bash
cd chapter-01-communication-patterns/
chmod +x run_benchmark.sh
./run_benchmark.sh
```

**If you want to see specific results:**
- Click the chapter links above for detailed documentation
- Each chapter README explains what I implemented and discovered
- All performance data and analysis is included

## My Next Steps

Currently working through the chapters systematically. After each completion, I:
1. Document what I learned (successes and failures)
2. Update this overview with key insights
3. Push everything to GitHub for sharing
4. Plan the next chapter based on what I discovered

## Why This Approach Works

**Systematic learning:** Each chapter builds on previous knowledge
**Real hardware:** Testing on actual cluster reveals practical limitations  
**Documentation-driven:** Writing forces me to truly understand concepts
**Failure-friendly:** I document what doesn't work and why

## Connect With Me

This is a learning project, so I'm happy to discuss approaches, share results, or help others getting started with MPI. The goal is building real parallel computing skills through hands-on experience.

---

*Last updated: January 2026*  
*Next milestone: Complete Chapter 3 (Advanced MPI Features)*
