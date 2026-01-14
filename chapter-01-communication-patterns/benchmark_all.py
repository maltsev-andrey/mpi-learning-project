#!/usr/bin/env python3
"""
Combined MPI Communication Benchmark Suite
Chapter 1: MPI Communication Patterns

This script runs all benchmarks and generates a comprehensive report.

Run: mpirun -np 2 --hostfile hostfile python benchmark_all.py --p2p
     mpirun -np 24 --hostfile hostfile python benchmark_all.py --collective
     mpirun -np 24 --hostfile hostfile python benchmark_all.py --scaling
"""

from mpi4py import MPI
import numpy as np
import json
import argparse
from datetime import datetime

# Import benchmark functions
WARMUP = 50
ITERATIONS = 1000


def ping_pong(comm, size_bytes, iterations):
    """Basic ping-pong for latency measurement."""
    rank = comm.Get_rank()
    buf = np.ones(max(1, size_bytes), dtype='B')
    recv = np.empty(max(1, size_bytes), dtype='B')
    
    for _ in range(WARMUP):
        if rank == 0:
            comm.Send(buf[:size_bytes] if size_bytes > 0 else buf[:0], dest=1, tag=0)
            comm.Recv(recv[:size_bytes] if size_bytes > 0 else recv[:0], source=1, tag=0)
        elif rank == 1:
            comm.Recv(recv[:size_bytes] if size_bytes > 0 else recv[:0], source=0, tag=0)
            comm.Send(buf[:size_bytes] if size_bytes > 0 else buf[:0], dest=0, tag=0)
    
    comm.Barrier()
    start = MPI.Wtime()
    
    for _ in range(iterations):
        if rank == 0:
            comm.Send(buf[:size_bytes] if size_bytes > 0 else buf[:0], dest=1, tag=0)
            comm.Recv(recv[:size_bytes] if size_bytes > 0 else recv[:0], source=1, tag=0)
        elif rank == 1:
            comm.Recv(recv[:size_bytes] if size_bytes > 0 else recv[:0], source=0, tag=0)
            comm.Send(buf[:size_bytes] if size_bytes > 0 else buf[:0], dest=0, tag=0)
    
    comm.Barrier()
    end = MPI.Wtime()
    
    return (end - start) / (2 * iterations)


def allreduce_bench(comm, size_bytes, iterations):
    """Allreduce benchmark."""
    count = max(1, size_bytes // 8)
    send = np.ones(count, dtype='d')
    recv = np.empty(count, dtype='d')
    
    for _ in range(WARMUP):
        comm.Allreduce(send, recv, op=MPI.SUM)
    
    comm.Barrier()
    start = MPI.Wtime()
    
    for _ in range(iterations):
        comm.Allreduce(send, recv, op=MPI.SUM)
    
    comm.Barrier()
    end = MPI.Wtime()
    
    return (end - start) / iterations


def run_scaling_study(comm):
    """
    Allreduce scaling study - shows how performance changes with process count.
    Run this with different -np values to build scaling data.
    """
    rank = comm.Get_rank()
    size = comm.Get_size()
    
    results = {}
    test_sizes = [8, 1024, 65536, 1048576]  # 8B, 1KB, 64KB, 1MB
    
    if rank == 0:
        print(f"\nAllreduce Scaling Study with {size} processes")
        print("-" * 50)
    
    for msg_size in test_sizes:
        iters = 1000 if msg_size < 100000 else 100
        latency = allreduce_bench(comm, msg_size, iters)
        
        if rank == 0:
            bandwidth = (msg_size / latency) / 1e9 if latency > 0 else 0
            results[msg_size] = {
                'latency_us': latency * 1e6,
                'bandwidth_gbps': bandwidth
            }
            
            size_str = f"{msg_size}B" if msg_size < 1024 else \
                       f"{msg_size//1024}KB" if msg_size < 1048576 else \
                       f"{msg_size//1048576}MB"
            print(f"  {size_str:>6}: {latency*1e6:10.2f} μs, {bandwidth:.4f} GB/s")
    
    return results


def run_halo_exchange_pattern(comm):
    """
    Simulate halo exchange pattern common in stencil codes.
    Each process exchanges with left and right neighbors.
    """
    rank = comm.Get_rank()
    size = comm.Get_size()
    
    if size < 2:
        if rank == 0:
            print("Need at least 2 processes for halo exchange")
        return {}
    
    left = (rank - 1) % size
    right = (rank + 1) % size
    
    results = {}
    test_sizes = [1024, 4096, 16384, 65536, 262144]
    
    if rank == 0:
        print(f"\nHalo Exchange Pattern with {size} processes")
        print("-" * 50)
    
    for msg_size in test_sizes:
        send_left = np.ones(msg_size, dtype='B')
        send_right = np.ones(msg_size, dtype='B')
        recv_left = np.empty(msg_size, dtype='B')
        recv_right = np.empty(msg_size, dtype='B')
        
        iters = 1000 if msg_size < 100000 else 100
        
        # Warmup
        for _ in range(WARMUP):
            comm.Sendrecv(send_right, dest=right, sendtag=0,
                         recvbuf=recv_left, source=left, recvtag=0)
            comm.Sendrecv(send_left, dest=left, sendtag=1,
                         recvbuf=recv_right, source=right, recvtag=1)
        
        comm.Barrier()
        start = MPI.Wtime()
        
        for _ in range(iters):
            comm.Sendrecv(send_right, dest=right, sendtag=0,
                         recvbuf=recv_left, source=left, recvtag=0)
            comm.Sendrecv(send_left, dest=left, sendtag=1,
                         recvbuf=recv_right, source=right, recvtag=1)
        
        comm.Barrier()
        end = MPI.Wtime()
        
        latency = (end - start) / iters
        # Total data moved: 4 * msg_size (2 send + 2 recv)
        bandwidth = (4 * msg_size / latency) / 1e9
        
        if rank == 0:
            results[msg_size] = {
                'latency_us': latency * 1e6,
                'bandwidth_gbps': bandwidth
            }
            
            size_str = f"{msg_size}B" if msg_size < 1024 else \
                       f"{msg_size//1024}KB" if msg_size < 1048576 else \
                       f"{msg_size//1048576}MB"
            print(f"  {size_str:>6}: {latency*1e6:10.2f} μs, "
                  f"{bandwidth:.4f} GB/s (bidirectional)")
    
    return results


def main():
    parser = argparse.ArgumentParser(description='MPI Communication Benchmark Suite')
    parser.add_argument('--p2p', action='store_true', help='Run point-to-point tests')
    parser.add_argument('--collective', action='store_true', help='Run collective tests')
    parser.add_argument('--scaling', action='store_true', help='Run scaling study')
    parser.add_argument('--halo', action='store_true', help='Run halo exchange pattern')
    parser.add_argument('--all', action='store_true', help='Run all tests')
    args = parser.parse_args()
    
    # Default to all if nothing specified
    if not (args.p2p or args.collective or args.scaling or args.halo or args.all):
        args.all = True
    
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()
    
    proc_name = MPI.Get_processor_name()
    all_names = comm.gather(proc_name, root=0)
    
    if rank == 0:
        print("=" * 70)
        print("MPI COMMUNICATION BENCHMARK SUITE")
        print("Chapter 1: MPI Communication Patterns")
        print("=" * 70)
        print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Processes: {size}")
        print(f"Hosts: {sorted(set(all_names))}")
        print()
    
    all_results = {
        'metadata': {
            'date': datetime.now().isoformat(),
            'num_processes': size,
            'hosts': list(set(all_names)) if rank == 0 else []
        }
    }
    
    # Point-to-point (requires exactly 2 processes)
    if (args.p2p or args.all) and size == 2:
        if rank == 0:
            print("\n" + "=" * 70)
            print("POINT-TO-POINT BENCHMARKS")
            print("=" * 70)
        
        p2p_results = {}
        sizes = [0, 8, 64, 512, 4096, 32768, 262144, 1048576, 4194304]
        
        for msg_size in sizes:
            iters = 10000 if msg_size < 10000 else 1000 if msg_size < 1000000 else 100
            latency = ping_pong(comm, msg_size, iters)
            
            if rank == 0:
                bandwidth = (msg_size / latency) / 1e9 if latency > 0 and msg_size > 0 else 0
                p2p_results[msg_size] = {
                    'latency_us': latency * 1e6,
                    'bandwidth_gbps': bandwidth
                }
                
                size_str = f"{msg_size}B" if msg_size < 1024 else \
                           f"{msg_size//1024}KB" if msg_size < 1048576 else \
                           f"{msg_size//1048576}MB"
                print(f"  {size_str:>6}: {latency*1e6:10.2f} μs, {bandwidth:.4f} GB/s")
        
        all_results['p2p'] = p2p_results
    
    # Collective operations
    if args.collective or args.all:
        if rank == 0:
            print("\n" + "=" * 70)
            print("COLLECTIVE OPERATION BENCHMARKS")
            print("=" * 70)
        
        collective_results = {}
        
        # Barrier
        for _ in range(WARMUP):
            comm.Barrier()
        comm.Barrier()
        start = MPI.Wtime()
        for _ in range(10000):
            comm.Barrier()
        comm.Barrier()
        end = MPI.Wtime()
        barrier_lat = (end - start) / 10000
        
        if rank == 0:
            print(f"\nBarrier: {barrier_lat*1e6:.2f} μs")
            collective_results['barrier'] = {'latency_us': barrier_lat * 1e6}
        
        # Allreduce at different sizes
        if rank == 0:
            print("\nAllreduce:")
        
        allreduce_results = {}
        for msg_size in [8, 1024, 65536, 1048576]:
            iters = 1000 if msg_size < 100000 else 100
            latency = allreduce_bench(comm, msg_size, iters)
            
            if rank == 0:
                bandwidth = (msg_size / latency) / 1e9 if latency > 0 else 0
                allreduce_results[msg_size] = {
                    'latency_us': latency * 1e6,
                    'bandwidth_gbps': bandwidth
                }
                size_str = f"{msg_size}B" if msg_size < 1024 else \
                           f"{msg_size//1024}KB" if msg_size < 1048576 else \
                           f"{msg_size//1048576}MB"
                print(f"  {size_str:>6}: {latency*1e6:10.2f} μs, {bandwidth:.4f} GB/s")
        
        collective_results['allreduce'] = allreduce_results
        all_results['collective'] = collective_results
    
    # Scaling study
    if args.scaling or args.all:
        if rank == 0:
            print("\n" + "=" * 70)
            print("SCALING STUDY")
            print("=" * 70)
        
        scaling_results = run_scaling_study(comm)
        all_results['scaling'] = {'allreduce': scaling_results, 'num_procs': size}
    
    # Halo exchange
    if args.halo or args.all:
        if rank == 0:
            print("\n" + "=" * 70)
            print("HALO EXCHANGE PATTERN")
            print("=" * 70)
        
        halo_results = run_halo_exchange_pattern(comm)
        all_results['halo_exchange'] = halo_results
    
    # Save results
    if rank == 0:
        filename = f'results/benchmark_np{size}.json'
        with open(filename, 'w') as f:
            # Convert int keys to strings
            def convert_keys(obj):
                if isinstance(obj, dict):
                    return {str(k): convert_keys(v) for k, v in obj.items()}
                return obj
            json.dump(convert_keys(all_results), f, indent=2)
        
        print("\n" + "=" * 70)
        print(f"Results saved to {filename}")
        print("=" * 70)


if __name__ == '__main__':
    main()
