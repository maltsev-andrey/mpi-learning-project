#!/bin/bash
#
# Heat Equation 2D - Extended Benchmark Script
# Chapter 2: Domain Decomposition - Finding the 64KB Boundary
#
# Usage:
#   ./run_extended.sh xlarge      # Test 2000x2000 grid
#   ./run_extended.sh huge        # Test 4000x4000 grid  
#   ./run_extended.sh boundary    # Find where 64KB boundary hits 1D
#   ./run_extended.sh scaling     # Scaling study across grid sizes
#   ./run_extended.sh full        # Complete benchmark suite

chmod +x "$0"

# Configuration
HOSTFILE="/nfs/shared/cluster_config/hostfile_cpu"
MPI_OPTS="--map-by node --mca btl_tcp_if_include 10.10.10.0/24 --mca oob_tcp_if_include 10.10.10.0/24"
NP=20
ITERATIONS=200  # Reduced for large grids

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
NC='\033[0m'

run_solver() {
    local np=$1
    local nx=$2
    local ny=$3
    local decomp=$4
    local iters=$5
    
    echo -e "${GREEN}Running: np=$np, grid=${ny}x${nx}, decomp=$decomp, iterations=$iters${NC}"
    
    mpirun -np $np --hostfile $HOSTFILE $MPI_OPTS \
        python3 heat2d_solver.py --nx $nx --ny $ny --decomp $decomp --iterations $iters
    
    echo ""
}

print_header() {
    echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${CYAN}  $1${NC}"
    echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
}

print_theory() {
    local nx=$1
    local np=$2
    
    # 1D: message size = nx * 8 bytes (full row)
    local msg_1d=$((nx * 8))
    local msg_1d_kb=$(echo "scale=2; $msg_1d / 1024" | bc)
    
    # 2D: approximate message size (depends on grid shape)
    # For 5x4 grid: rows = ny/5, cols = nx/4
    # Message = max(row_size, col_size) * 8
    local msg_2d_approx=$((nx * 8 / 2))  # Rough approximation
    local msg_2d_kb=$(echo "scale=2; $msg_2d_approx / 1024" | bc)
    
    echo -e "${YELLOW}Theoretical Analysis for ${nx}x${nx} grid:${NC}"
    echo "  1D message size: ${msg_1d_kb} KB per boundary"
    if (( msg_1d > 65536 )); then
        echo -e "  ${RED}⚠ WARNING: Exceeds 64KB boundary!${NC}"
    else
        echo "  ✓ Under 64KB boundary"
    fi
    echo ""
}

case "${1:-help}" in
    xlarge)
        print_header "Extra Large Grid Test (2000×2000)"
        print_theory 2000 $NP
        
        echo "--- 1D Decomposition ---"
        run_solver $NP 2000 2000 1d $ITERATIONS
        
        echo "--- 2D Decomposition ---"
        run_solver $NP 2000 2000 2d $ITERATIONS
        ;;
    
    huge)
        print_header "Huge Grid Test (4000×4000)"
        print_theory 4000 $NP
        
        echo "--- 1D Decomposition ---"
        run_solver $NP 4000 4000 1d $ITERATIONS
        
        echo "--- 2D Decomposition ---"
        run_solver $NP 4000 4000 2d $ITERATIONS
        ;;
    
    massive)
        print_header "Massive Grid Test (8000×8000)"
        echo -e "${RED}WARNING: This will use significant memory!${NC}"
        print_theory 8000 $NP
        
        echo "--- 1D Decomposition ---"
        run_solver $NP 8000 8000 1d 100
        
        echo "--- 2D Decomposition ---"
        run_solver $NP 8000 8000 2d 100
        ;;
    
    boundary)
        print_header "64KB Boundary Investigation"
        echo "Testing grid sizes to find where 1D hits the 64KB TCP boundary"
        echo ""
        echo "64KB = 65536 bytes = 8192 doubles"
        echo "So 1D decomposition hits boundary at grid width ≈ 8192"
        echo ""
        
        # Test various sizes around the boundary
        for size in 2000 4000 6000 8000; do
            msg_size=$((size * 8))
            msg_kb=$(echo "scale=1; $msg_size / 1024" | bc)
            
            echo -e "${YELLOW}━━━ Grid ${size}×${size} (1D message: ${msg_kb} KB) ━━━${NC}"
            
            if (( msg_size > 65536 )); then
                echo -e "${RED}⚠ EXCEEDS 64KB BOUNDARY${NC}"
            fi
            
            echo "1D Decomposition:"
            run_solver $NP $size $size 1d 100
            
            echo "2D Decomposition:"
            run_solver $NP $size $size 2d 100
            
            echo ""
        done
        ;;
    
    scaling)
        print_header "Scaling Study: Grid Size vs Performance"
        
        echo "| Grid | Decomp | Comm/iter | Time(s) | Throughput |"
        echo "|------|--------|-----------|---------|------------|"
        
        for size in 200 500 1000 2000; do
            echo ""
            echo -e "${YELLOW}--- Grid ${size}×${size} ---${NC}"
            
            run_solver $NP $size $size 1d 300
            run_solver $NP $size $size 2d 300
        done
        ;;
    
    full)
        print_header "Complete Chapter 2 Benchmark Suite"
        echo "This will run all tests. Estimated time: 5-10 minutes"
        echo ""
        
        # Standard tests
        print_header "Part 1: Standard Grid Sizes"
        for size in 500 1000; do
            echo -e "${YELLOW}--- Grid ${size}×${size} ---${NC}"
            run_solver $NP $size $size 1d 500
            run_solver $NP $size $size 2d 500
        done
        
        # Large grid tests
        print_header "Part 2: Large Grids"
        for size in 2000 4000; do
            echo -e "${YELLOW}--- Grid ${size}×${size} ---${NC}"
            print_theory $size $NP
            run_solver $NP $size $size 1d 200
            run_solver $NP $size $size 2d 200
        done
        
        # Boundary test
        print_header "Part 3: 64KB Boundary Test (8000×8000)"
        print_theory 8000 $NP
        run_solver $NP 8000 8000 1d 50
        run_solver $NP 8000 8000 2d 50
        
        print_header "Benchmark Complete!"
        echo "Results can be used for Chapter 2 documentation."
        ;;
    
    quick)
        # Quick test for debugging
        print_header "Quick Test"
        run_solver 4 100 100 2d 100
        ;;
    
    *)
        echo "Heat Equation 2D - Extended Benchmarks"
        echo ""
        echo "Usage: ./run_extended.sh <command>"
        echo ""
        echo "Commands:"
        echo "  xlarge    - 2000×2000 grid (1D msg: 16KB)"
        echo "  huge      - 4000×4000 grid (1D msg: 32KB)"
        echo "  massive   - 8000×8000 grid (1D msg: 64KB - boundary!)"
        echo "  boundary  - Test multiple sizes to find 64KB boundary effect"
        echo "  scaling   - Scaling study across grid sizes"
        echo "  full      - Complete benchmark suite (takes 5-10 min)"
        echo ""
        echo "64KB Boundary Analysis:"
        echo "  1D decomposition message size = grid_width × 8 bytes"
        echo "  64KB boundary at grid_width ≈ 8192"
        echo ""
        echo "  Grid Size | 1D Message | 2D Message (approx)"
        echo "  ----------|------------|--------------------"
        echo "    1000    |    8 KB    |    ~4 KB"
        echo "    2000    |   16 KB    |    ~8 KB"
        echo "    4000    |   32 KB    |   ~16 KB"
        echo "    8000    |   64 KB    |   ~32 KB  ← BOUNDARY"
        echo "   16000    |  128 KB    |   ~64 KB"
        ;;
esac
