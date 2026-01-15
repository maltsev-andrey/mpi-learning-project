#!/usr/bin/env python3
"""
2D Heat Equation Solver with Domain Decomposition
Chapter 2: Domain Decomposition Strategies

Solves the 2D heat equation:
    ∂u/∂t = α(∂²u/∂x² + ∂²u/∂y²)

Using explicit finite differences (Jacobi iteration for steady-state).

Supports both 1D (strip) and 2D (block) decomposition for comparison.

Run examples:
    mpirun -np 20 python heat2d_solver.py --nx 1000 --ny 1000 --decomp 2d
    mpirun -np 20 python heat2d_solver.py --nx 1000 --ny 1000 --decomp 1d
"""

from mpi4py import MPI
import numpy as np
import argparse
import time
from typing import Tuple, Optional
from decomposition import (
    create_decomposition, 
    create_1d_decomposition,
    allocate_local_array,
    exchange_halos,
    gather_global_array,
    get_communication_volume,
    DecompositionInfo
)


def initialize_problem(decomp: DecompositionInfo, 
                       num_ghosts: int = 1) -> np.ndarray:
    """
    Initialize the local domain with boundary conditions.
    
    Boundary conditions:
    - Top (y=0): u = 100 (hot)
    - Bottom (y=Ly): u = 0 (cold)
    - Left (x=0): u = 0 (cold)
    - Right (x=Lx): u = 0 (cold)
    - Interior: u = 0 (initial)
    """
    u = allocate_local_array(decomp, num_ghosts)
    g = num_ghosts
    
    # Check if this process owns boundary regions
    # Top boundary (y=0, first row of global domain)
    if decomp.global_start_y == 0:
        u[g, :] = 100.0  # Hot top boundary
    
    # Bottom boundary (y=Ny-1, last row of global domain)
    if decomp.global_end_y == decomp.global_ny:
        u[-g-1, :] = 0.0  # Cold bottom boundary
    
    # Left boundary (x=0)
    if decomp.global_start_x == 0:
        u[:, g] = 0.0  # Cold left boundary
    
    # Right boundary (x=Nx-1)
    if decomp.global_end_x == decomp.global_nx:
        u[:, -g-1] = 0.0  # Cold right boundary
    
    return u


def apply_boundary_conditions(u: np.ndarray, 
                               decomp: DecompositionInfo,
                               num_ghosts: int = 1) -> None:
    """
    Apply Dirichlet boundary conditions.
    Called after each iteration to enforce fixed boundary values.
    """
    g = num_ghosts
    
    # Top boundary (y=0)
    if decomp.global_start_y == 0:
        u[g, g:-g] = 100.0
    
    # Bottom boundary (y=Ny-1)
    if decomp.global_end_y == decomp.global_ny:
        u[-g-1, g:-g] = 0.0
    
    # Left boundary (x=0)
    if decomp.global_start_x == 0:
        u[g:-g, g] = 0.0
    
    # Right boundary (x=Nx-1)
    if decomp.global_end_x == decomp.global_nx:
        u[g:-g, -g-1] = 0.0


def jacobi_iteration(u: np.ndarray, 
                     u_new: np.ndarray,
                     decomp: DecompositionInfo,
                     num_ghosts: int = 1) -> float:
    """
    Perform one Jacobi iteration for the 2D Laplacian.
    
    5-point stencil:
        u_new[i,j] = 0.25 * (u[i-1,j] + u[i+1,j] + u[i,j-1] + u[i,j+1])
    
    Returns:
        Maximum local change (for convergence check)
    """
    g = num_ghosts
    
    # Interior update (excluding ghost cells and boundaries)
    # Slice indices for interior points
    i_start, i_end = g, -g
    j_start, j_end = g, -g
    
    # Adjust for domain boundaries (don't update boundary points)
    if decomp.global_start_y == 0:
        i_start = g + 1
    if decomp.global_end_y == decomp.global_ny:
        i_end = -g - 1
    if decomp.global_start_x == 0:
        j_start = g + 1
    if decomp.global_end_x == decomp.global_nx:
        j_end = -g - 1
    
    # Jacobi update using numpy slicing for efficiency
    u_new[i_start:i_end, j_start:j_end] = 0.25 * (
        u[i_start-1:i_end-1, j_start:j_end] +  # North
        u[i_start+1:i_end+1 if i_end != -1 else None, j_start:j_end] +  # South
        u[i_start:i_end, j_start-1:j_end-1] +  # West
        u[i_start:i_end, j_start+1:j_end+1 if j_end != -1 else None]    # East
    )
    
    # Handle the edge case where slice end is -1 (which would be wrong)
    # Simpler approach: explicit loop boundaries
    ny, nx = u.shape
    inner_i_end = ny - g if i_end == -g else ny + i_end
    inner_j_end = nx - g if j_end == -g else nx + j_end
    
    # Recompute with explicit indices
    u_new[i_start:inner_i_end, j_start:inner_j_end] = 0.25 * (
        u[i_start-1:inner_i_end-1, j_start:inner_j_end] +
        u[i_start+1:inner_i_end+1, j_start:inner_j_end] +
        u[i_start:inner_i_end, j_start-1:inner_j_end-1] +
        u[i_start:inner_i_end, j_start+1:inner_j_end+1]
    )
    
    # Compute max change for convergence
    diff = np.abs(u_new[i_start:inner_i_end, j_start:inner_j_end] - 
                  u[i_start:inner_i_end, j_start:inner_j_end])
    local_max_diff = np.max(diff) if diff.size > 0 else 0.0
    
    return local_max_diff


def solve_heat_equation(decomp: DecompositionInfo,
                        max_iterations: int = 10000,
                        tolerance: float = 1e-6,
                        print_interval: int = 1000) -> Tuple[np.ndarray, dict]:
    """
    Solve 2D heat equation using Jacobi iteration.
    
    Args:
        decomp: Domain decomposition information
        max_iterations: Maximum number of iterations
        tolerance: Convergence tolerance
        print_interval: Print progress every N iterations
    
    Returns:
        (solution array, statistics dictionary)
    """
    comm = decomp.cart_comm
    rank = comm.Get_rank()
    num_ghosts = 1
    
    # Initialize arrays
    u = initialize_problem(decomp, num_ghosts)
    u_new = u.copy()
    
    # Statistics
    stats = {
        'iterations': 0,
        'converged': False,
        'final_residual': 0.0,
        'total_time': 0.0,
        'comm_time': 0.0,
        'compute_time': 0.0
    }
    
    # Timing
    comm.Barrier()
    start_time = MPI.Wtime()
    comm_time = 0.0
    compute_time = 0.0
    
    global_max_diff = np.array([1.0])
    
    for iteration in range(max_iterations):
        # Exchange halos
        t_comm_start = MPI.Wtime()
        exchange_halos(u, decomp, num_ghosts)
        t_comm_end = MPI.Wtime()
        comm_time += t_comm_end - t_comm_start
        
        # Jacobi iteration
        t_compute_start = MPI.Wtime()
        local_max_diff = jacobi_iteration(u, u_new, decomp, num_ghosts)
        t_compute_end = MPI.Wtime()
        compute_time += t_compute_end - t_compute_start
        
        # Apply boundary conditions
        apply_boundary_conditions(u_new, decomp, num_ghosts)
        
        # Swap arrays
        u, u_new = u_new, u
        
        # Check convergence (every 100 iterations to reduce communication)
        if iteration % 100 == 0:
            t_comm_start = MPI.Wtime()
            local_diff_arr = np.array([local_max_diff])
            comm.Allreduce(local_diff_arr, global_max_diff, op=MPI.MAX)
            t_comm_end = MPI.Wtime()
            comm_time += t_comm_end - t_comm_start
            
            if rank == 0 and iteration % print_interval == 0:
                print(f"  Iteration {iteration:6d}: max_diff = {global_max_diff[0]:.6e}")
            
            if global_max_diff[0] < tolerance:
                stats['converged'] = True
                stats['iterations'] = iteration + 1
                break
    
    comm.Barrier()
    end_time = MPI.Wtime()
    
    # Final convergence check
    local_diff_arr = np.array([local_max_diff])
    comm.Allreduce(local_diff_arr, global_max_diff, op=MPI.MAX)
    
    stats['iterations'] = iteration + 1
    stats['final_residual'] = global_max_diff[0]
    stats['total_time'] = end_time - start_time
    stats['comm_time'] = comm_time
    stats['compute_time'] = compute_time
    
    return u, stats


def run_benchmark(global_nx: int, 
                  global_ny: int,
                  decomp_type: str = '2d',
                  px: int = None,
                  py: int = None,
                  max_iterations: int = 1000,
                  tolerance: float = 1e-10) -> dict:
    """
    Run heat equation benchmark with specified decomposition.
    
    Args:
        global_nx, global_ny: Global grid size
        decomp_type: '1d' or '2d'
        px, py: Process grid dimensions (for 2d) or None for auto
        max_iterations: Max iterations
        tolerance: Convergence tolerance
    
    Returns:
        Dictionary with benchmark results
    """
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()
    
    # Create decomposition
    if decomp_type == '1d':
        decomp = create_1d_decomposition(comm, global_nx, global_ny, split_direction='y')
    else:
        decomp = create_decomposition(comm, global_nx, global_ny, px=px, py=py)
    
    # Get communication volume
    comm_vol = get_communication_volume(decomp)
    
    if rank == 0:
        print(f"\nDecomposition: {decomp_type.upper()}")
        print(f"Process grid: {decomp.py} x {decomp.px}")
        print(f"Local domain: {decomp.local_ny} x {decomp.local_nx}")
        print(f"Communication per iteration: {comm_vol['total_bytes_per_iteration']} bytes")
        print(f"Messages per iteration: {comm_vol['messages_per_iteration']}")
        print()
    
    # Solve
    u, stats = solve_heat_equation(
        decomp, 
        max_iterations=max_iterations,
        tolerance=tolerance,
        print_interval=max(100, max_iterations // 10)
    )
    
    # Collect results
    results = {
        'decomp_type': decomp_type,
        'px': decomp.px,
        'py': decomp.py,
        'global_nx': global_nx,
        'global_ny': global_ny,
        'local_nx': decomp.local_nx,
        'local_ny': decomp.local_ny,
        'num_processes': size,
        'comm_bytes_per_iter': comm_vol['total_bytes_per_iteration'],
        'messages_per_iter': comm_vol['messages_per_iteration'],
        **stats
    }
    
    # Performance metrics
    total_points = global_nx * global_ny
    grid_updates = total_points * stats['iterations']
    
    if stats['total_time'] > 0:
        results['throughput_Mpoints_per_sec'] = (grid_updates / stats['total_time']) / 1e6
        results['time_per_iteration_ms'] = (stats['total_time'] / stats['iterations']) * 1000
        results['comm_fraction'] = stats['comm_time'] / stats['total_time']
    
    if rank == 0:
        print(f"\nResults:")
        print(f"  Iterations: {stats['iterations']}")
        print(f"  Converged: {stats['converged']}")
        print(f"  Final residual: {stats['final_residual']:.6e}")
        print(f"  Total time: {stats['total_time']:.3f} s")
        print(f"  Compute time: {stats['compute_time']:.3f} s ({100*stats['compute_time']/stats['total_time']:.1f}%)")
        print(f"  Comm time: {stats['comm_time']:.3f} s ({100*stats['comm_time']/stats['total_time']:.1f}%)")
        print(f"  Throughput: {results.get('throughput_Mpoints_per_sec', 0):.2f} Mpoints/s")
        print(f"  Time per iteration: {results.get('time_per_iteration_ms', 0):.3f} ms")
    
    return results


def main():
    parser = argparse.ArgumentParser(description='2D Heat Equation Solver')
    parser.add_argument('--nx', type=int, default=500, help='Global grid size in x')
    parser.add_argument('--ny', type=int, default=500, help='Global grid size in y')
    parser.add_argument('--decomp', choices=['1d', '2d'], default='2d',
                        help='Decomposition type')
    parser.add_argument('--px', type=int, default=None, help='Processes in x direction')
    parser.add_argument('--py', type=int, default=None, help='Processes in y direction')
    parser.add_argument('--iterations', type=int, default=1000,
                        help='Maximum iterations')
    parser.add_argument('--tolerance', type=float, default=1e-10,
                        help='Convergence tolerance')
    parser.add_argument('--output', type=str, default=None,
                        help='Save final solution to file')
    
    args = parser.parse_args()
    
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()
    
    if rank == 0:
        print("=" * 70)
        print("2D Heat Equation Solver")
        print("Chapter 2: Domain Decomposition Strategies")
        print("=" * 70)
        print(f"Grid size: {args.ny} x {args.nx}")
        print(f"Processes: {size}")
        print(f"Max iterations: {args.iterations}")
        print(f"Tolerance: {args.tolerance}")
    
    results = run_benchmark(
        global_nx=args.nx,
        global_ny=args.ny,
        decomp_type=args.decomp,
        px=args.px,
        py=args.py,
        max_iterations=args.iterations,
        tolerance=args.tolerance
    )
    
    # Optionally save solution
    if args.output and rank == 0:
        # Would need to gather solution first
        print(f"\nNote: Solution output not implemented yet")
    
    if rank == 0:
        print("\n" + "=" * 70)
        print("Benchmark complete!")
        print("=" * 70)


if __name__ == '__main__':
    main()