#!/bin/bash
#
# MPI Communication Benchmark Runner
# Chapter 1: MPI Communication Patterns
#
# Usage: ./run_benchmarks.sh
#
# This script runs the benchmark suite across HPC cluster with various
# process counts to measure scaling behavior.

# Configuration - adjust for HPC cluster
chmod +x "$0"

HOSTFILE="${HOSTFILE:-hostfile}"
RESULTS_DIR="results"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# MPI options for internal network
MPI_OPTS="--map-by node --mca btl_tcp_if_include 10.10.10.0/24 --mca oob_tcp_if_include 10.10.10.0/24"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "========================================"
echo "MPI Communication Benchmark Suite"
echo "========================================"
echo "Date: $(date)"
echo "Hostfile: $HOSTFILE"
echo ""

# Create results directory
mkdir -p $RESULTS_DIR

# Check hostfile exists
if [ ! -f "$HOSTFILE" ]; then
    echo -e "${YELLOW}Warning: $HOSTFILE not found. Creating default...${NC}"
    cat > $HOSTFILE << EOF
srv-hpc-01 slots=8
srv-hpc-02 slots=12
srv-hpc-03 slots=12
srv-hpc-04 slots=12
srv-hpc-05 slots=12
EOF
    echo "Created hostfile with 5 nodes x 4 slots = 20 processes max"
fi

echo "Contents of $HOSTFILE:"
cat $HOSTFILE
echo ""

# Function to run benchmark with error handling
run_benchmark() {
    local np=$1
    local script=$2
    local desc=$3
    
    echo -e "${GREEN}Running: $desc (np=$np)${NC}"
    mpirun -np $np --hostfile $HOSTFILE $MPI_OPTS python $script
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Completed successfully${NC}"
    else
        echo -e "${RED}✗ Failed${NC}"
    fi
    echo ""
}

# ============================================
# Point-to-Point Benchmarks (2 processes)
# ============================================
echo "========================================"
echo "1. POINT-TO-POINT BENCHMARKS"
echo "========================================"

run_benchmark 2 benchmark_p2p.py "Point-to-point latency and bandwidth"

# ============================================
# Collective Benchmarks (varying process count)
# ============================================
echo "========================================"
echo "2. COLLECTIVE OPERATION BENCHMARKS"
echo "========================================"

for np in 4 8 12 16 20 24; do
    run_benchmark $np benchmark_collective.py "Collective operations"
done

# ============================================
# Combined Benchmarks with Scaling Study
# ============================================
echo "========================================"
echo "3. SCALING STUDY"
echo "========================================"

for np in 2 4 8 12 16 20 24; do
    run_benchmark $np benchmark_all.py "Combined benchmark with scaling"
done

# ============================================
# Generate Summary Report
# ============================================
echo "========================================"
echo "4. GENERATING SUMMARY"
echo "========================================"

# Check if results exist
if [ -f "$RESULTS_DIR/p2p_results.json" ]; then
    echo "Point-to-point results: $RESULTS_DIR/p2p_results.json"
fi

for np in 4 8 12 16 20 24; do
    if [ -f "$RESULTS_DIR/collective_results_np${np}.json" ]; then
        echo "Collective results (np=$np): $RESULTS_DIR/collective_results_np${np}.json"
    fi
done

echo ""
echo "========================================"
echo "BENCHMARK COMPLETE"
echo "========================================"
echo "Results are in: $RESULTS_DIR/"
echo ""
echo "To analyze results, run:"
echo "  python analysis/plot_results.py"
echo ""
echo "Key metrics to look for:"
echo "  - Zero-byte latency (lower is better)"
echo "  - Peak bandwidth (higher is better)"
echo "  - Scaling efficiency (closer to 100% is better)"
