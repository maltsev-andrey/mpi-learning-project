#!/bin/bash
#
# Heat Equation 2D - Runner Script
# Chapter 2: Domain Decomposition
#
# Usage:
#   ./run.sh                      # Quick test (4 procs, 100x100, 2D)
#   ./run.sh test                 # Same as above
#   ./run.sh 1d                   # 1D decomposition (20 procs, 500x500)
#   ./run.sh 2d                   # 2D decomposition (20 procs, 500x500)
#   ./run.sh compare              # Run both 1D and 2D, compare results
#   ./run.sh custom 8 200 200 2d 300  # np=8, nx=200, ny=200, decomp=2d, iter=300

chmod +x "$0"

# Configuration
HOSTFILE="/nfs/shared/cluster_config/hostfile_cpu"
MPI_OPTS="--map-by node --mca btl_tcp_if_include 10.10.10.0/24 --mca oob_tcp_if_include 10.10.10.0/24"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

run_solver() {
    local np=$1
    local nx=$2
    local ny=$3
    local decomp=$4
    local iters=$5
    
    echo -e "${GREEN}Running: np=$np, grid=${ny}x${nx}, decomp=$decomp, iterations=$iters${NC}"
    echo "----------------------------------------"
    
    mpirun -np $np --hostfile $HOSTFILE $MPI_OPTS \
        python3 heat2d_solver.py --nx $nx --ny $ny --decomp $decomp --iterations $iters
    
    echo ""
}

case "${1:-test}" in
    test)
        echo -e "${YELLOW}=== Quick Test (4 processes, 100x100 grid) ===${NC}"
        run_solver 4 100 100 2d 200
        ;;
    
    1d)
        echo -e "${YELLOW}=== 1D Decomposition (20 processes, 500x500 grid) ===${NC}"
        run_solver 20 500 500 1d 500
        ;;
    
    2d)
        echo -e "${YELLOW}=== 2D Decomposition (20 processes, 500x500 grid) ===${NC}"
        run_solver 20 500 500 2d 500
        ;;
    
    compare)
        echo -e "${YELLOW}=== Comparing 1D vs 2D Decomposition ===${NC}"
        echo ""
        echo "--- 1D Decomposition ---"
        run_solver 20 500 500 1d 500
        echo ""
        echo "--- 2D Decomposition ---"
        run_solver 20 500 500 2d 500
        ;;
    
    large)
        echo -e "${YELLOW}=== Large Grid Test (1000x1000) ===${NC}"
        echo ""
        echo "--- 1D Decomposition ---"
        run_solver 20 1000 1000 1d 500
        echo ""
        echo "--- 2D Decomposition ---"
        run_solver 20 1000 1000 2d 500
        ;;
    
    custom)
        if [ $# -lt 6 ]; then
            echo "Usage: ./run.sh custom <np> <nx> <ny> <decomp> <iterations>"
            echo "Example: ./run.sh custom 8 200 200 2d 300"
            exit 1
        fi
        run_solver $2 $3 $4 $5 $6
        ;;
    
    *)
        echo "Heat Equation 2D Runner"
        echo ""
        echo "Usage: ./run.sh <command>"
        echo ""
        echo "Commands:"
        echo "  test     - Quick test (4 procs, 100x100, 2d)"
        echo "  1d       - 1D decomposition (20 procs, 500x500)"
        echo "  2d       - 2D decomposition (20 procs, 500x500)"
        echo "  compare  - Run both 1D and 2D for comparison"
        echo "  large    - Large grid test (1000x1000)"
        echo "  custom   - Custom: ./run.sh custom <np> <nx> <ny> <decomp> <iters>"
        ;;
esac
