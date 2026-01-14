#!/usr/bin/env python3
"""
MPI Collective Operations Benchmark
Chapter 1: MPI Communication Patterns

Tests all major collective operations:
- Bcast, Reduce, Allreduce
- Scatter, Gather, Allgather
- Alltoall
- Barrier

Run: mpirun -np 4 --hostfile hostfile python benchmark_collective.py
     mpirun -np 8 --hostfile hostfile python benchmark_collective.py
     ... up to 24 processes on your cluster
"""

from mpi4py import MPI
import numpy as np
import json
from datetime import datetime

# Configuration
WARMUP_ITERATIONS = 50
ITERATIONS = 1000
MESSAGE_SIZES = [4, 64, 256, 1024, 4096, 16384, 65536, 
                 262144, 1048576, 4194304, 16777216]


def benchmark_bcast(comm, size_bytes, iterations):
    """Benchmark MPI_Bcast."""
    rank = comm.Get_rank()
    data = np.ones(size_bytes, dtype='B')
    
    # Warmup
    for _ in range(WARMUP_ITERATIONS):
        comm.Bcast(data, root=0)
    
    comm.Barrier()
    start = MPI.Wtime()
    for _ in range(iterations):
        comm.Bcast(data, root=0)
    comm.Barrier()
    end = MPI.Wtime()
    
    return (end - start) / iterations


def benchmark_reduce(comm, size_bytes, iterations):
    """Benchmark MPI_Reduce."""
    count = size_bytes // 8  # doubles
    send_buf = np.ones(count, dtype='d')
    recv_buf = np.empty(count, dtype='d') if comm.Get_rank() == 0 else None
    
    # Warmup
    for _ in range(WARMUP_ITERATIONS):
        comm.Reduce(send_buf, recv_buf, op=MPI.SUM, root=0)
    
    comm.Barrier()
    start = MPI.Wtime()
    for _ in range(iterations):
        comm.Reduce(send_buf, recv_buf, op=MPI.SUM, root=0)
    comm.Barrier()
    end = MPI.Wtime()
    
    return (end - start) / iterations


def benchmark_allreduce(comm, size_bytes, iterations):
    """Benchmark MPI_Allreduce."""
    count = size_bytes // 8  # doubles
    send_buf = np.ones(count, dtype='d')
    recv_buf = np.empty(count, dtype='d')
    
    # Warmup
    for _ in range(WARMUP_ITERATIONS):
        comm.Allreduce(send_buf, recv_buf, op=MPI.SUM)
    
    comm.Barrier()
    start = MPI.Wtime()
    for _ in range(iterations):
        comm.Allreduce(send_buf, recv_buf, op=MPI.SUM)
    comm.Barrier()
    end = MPI.Wtime()
    
    return (end - start) / iterations


def benchmark_scatter(comm, size_bytes, iterations):
    """Benchmark MPI_Scatter."""
    rank = comm.Get_rank()
    size = comm.Get_size()
    
    chunk_size = size_bytes
    total_size = chunk_size * size
    
    if rank == 0:
        send_buf = np.ones(total_size, dtype='B')
    else:
        send_buf = None
    recv_buf = np.empty(chunk_size, dtype='B')
    
    # Warmup
    for _ in range(WARMUP_ITERATIONS):
        comm.Scatter(send_buf, recv_buf, root=0)
    
    comm.Barrier()
    start = MPI.Wtime()
    for _ in range(iterations):
        comm.Scatter(send_buf, recv_buf, root=0)
    comm.Barrier()
    end = MPI.Wtime()
    
    return (end - start) / iterations


def benchmark_gather(comm, size_bytes, iterations):
    """Benchmark MPI_Gather."""
    rank = comm.Get_rank()
    size = comm.Get_size()
    
    chunk_size = size_bytes
    total_size = chunk_size * size
    
    send_buf = np.ones(chunk_size, dtype='B')
    if rank == 0:
        recv_buf = np.empty(total_size, dtype='B')
    else:
        recv_buf = None
    
    # Warmup
    for _ in range(WARMUP_ITERATIONS):
        comm.Gather(send_buf, recv_buf, root=0)
    
    comm.Barrier()
    start = MPI.Wtime()
    for _ in range(iterations):
        comm.Gather(send_buf, recv_buf, root=0)
    comm.Barrier()
    end = MPI.Wtime()
    
    return (end - start) / iterations


def benchmark_allgather(comm, size_bytes, iterations):
    """Benchmark MPI_Allgather."""
    size = comm.Get_size()
    
    chunk_size = size_bytes
    total_size = chunk_size * size
    
    send_buf = np.ones(chunk_size, dtype='B')
    recv_buf = np.empty(total_size, dtype='B')
    
    # Warmup
    for _ in range(WARMUP_ITERATIONS):
        comm.Allgather(send_buf, recv_buf)
    
    comm.Barrier()
    start = MPI.Wtime()
    for _ in range(iterations):
        comm.Allgather(send_buf, recv_buf)
    comm.Barrier()
    end = MPI.Wtime()
    
    return (end - start) / iterations


def benchmark_alltoall(comm, size_bytes, iterations):
    """Benchmark MPI_Alltoall."""
    size = comm.Get_size()
    
    # Each process sends size_bytes to each other process
    send_buf = np.ones(size_bytes * size, dtype='B')
    recv_buf = np.empty(size_bytes * size, dtype='B')
    
    # Warmup
    for _ in range(WARMUP_ITERATIONS):
        comm.Alltoall(send_buf, recv_buf)
    
    comm.Barrier()
    start = MPI.Wtime()
    for _ in range(iterations):
        comm.Alltoall(send_buf, recv_buf)
    comm.Barrier()
    end = MPI.Wtime()
    
    return (end - start) / iterations


def benchmark_barrier(comm, iterations):
    """Benchmark MPI_Barrier."""
    # Warmup
    for _ in range(WARMUP_ITERATIONS):
        comm.Barrier()
    
    comm.Barrier()
    start = MPI.Wtime()
    for _ in range(iterations):
        comm.Barrier()
    comm.Barrier()
    end = MPI.Wtime()
    
    return (end - start) / iterations


def format_size(size_bytes):
    """Format byte size for display."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1048576:
        return f"{size_bytes/1024:.0f} KB"
    else:
        return f"{size_bytes/1048576:.0f} MB"


def main():
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()
    
    # Gather host information
    proc_name = MPI.Get_processor_name()
    all_names = comm.gather(proc_name, root=0)
    
    if rank == 0:
        print("=" * 70)
        print("MPI Collective Operations Benchmark")
        print("=" * 70)
        print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"MPI Implementation: {MPI.Get_library_version()[:50]}...")
        print(f"Processes: {size}")
        
        # Show host distribution
        host_counts = {}
        for name in all_names:
            host_counts[name] = host_counts.get(name, 0) + 1
        print("Host distribution:")
        for host, count in sorted(host_counts.items()):
            print(f"  {host}: {count} processes")
        print(f"Iterations: {ITERATIONS}")
        print()
    
    results = {'operations': {}}
    
    # Benchmark Barrier (no message size)
    if rank == 0:
        print("-" * 70)
        print("BARRIER")
        print("-" * 70)
    
    barrier_time = benchmark_barrier(comm, ITERATIONS * 10)
    
    if rank == 0:
        print(f"  Barrier latency: {barrier_time * 1e6:.2f} μs")
        results['operations']['barrier'] = {'latency_us': barrier_time * 1e6}
    
    # Benchmark collective operations
    operations = [
        ('Bcast', benchmark_bcast),
        ('Reduce', benchmark_reduce),
        ('Allreduce', benchmark_allreduce),
        ('Scatter', benchmark_scatter),
        ('Gather', benchmark_gather),
        ('Allgather', benchmark_allgather),
        ('Alltoall', benchmark_alltoall),
    ]
    
    for op_name, op_func in operations:
        if rank == 0:
            print()
            print("-" * 70)
            print(f"{op_name.upper()}")
            print("-" * 70)
        
        op_results = {}
        
        for msg_size in MESSAGE_SIZES:
            # Skip very large alltoall to avoid memory issues
            if op_name == 'Alltoall' and msg_size * size > 100_000_000:
                continue
            
            # Adjust iterations for large messages
            if msg_size > 1048576:
                iters = ITERATIONS // 10
            elif msg_size > 65536:
                iters = ITERATIONS // 2
            else:
                iters = ITERATIONS
            
            try:
                latency = op_func(comm, msg_size, iters)
                bandwidth = (msg_size / latency) / 1e9 if latency > 0 else 0
                
                if rank == 0:
                    print(f"  {format_size(msg_size):>8}: "
                          f"latency={latency*1e6:10.2f} μs, "
                          f"bandwidth={bandwidth:8.4f} GB/s")
                    
                    op_results[str(msg_size)] = {
                        'latency_us': latency * 1e6,
                        'bandwidth_gbps': bandwidth
                    }
            except Exception as e:
                if rank == 0:
                    print(f"  {format_size(msg_size):>8}: ERROR - {e}")
        
        if rank == 0:
            results['operations'][op_name.lower()] = op_results
    
    # Save results
    if rank == 0:
        results['metadata'] = {
            'date': datetime.now().isoformat(),
            'mpi_version': MPI.Get_library_version(),
            'num_processes': size,
            'hosts': list(set(all_names)),
            'host_distribution': host_counts,
            'iterations': ITERATIONS
        }
        
        filename = f'results/collective_results_np{size}.json'
        with open(filename, 'w') as f:
            json.dump(results, f, indent=2)
        
        print()
        print("=" * 70)
        print(f"Results saved to {filename}")
        print("=" * 70)
        
        # Summary analysis
        print()
        print("SUMMARY ANALYSIS")
        print("-" * 70)
        
        # Find best bandwidth for each operation
        for op_name in ['bcast', 'reduce', 'allreduce', 'scatter', 
                        'gather', 'allgather', 'alltoall']:
            if op_name in results['operations']:
                op_data = results['operations'][op_name]
                if op_data:
                    max_bw = max(v['bandwidth_gbps'] for v in op_data.values())
                    print(f"  {op_name:12s}: peak bandwidth = {max_bw:.4f} GB/s")
        
        print()
        print("Scaling observations:")
        print(f"  Barrier with {size} processes: {results['operations']['barrier']['latency_us']:.2f} μs")
        
        # Compare Reduce vs Allreduce overhead
        if 'reduce' in results['operations'] and 'allreduce' in results['operations']:
            # Get a medium message size comparison
            test_size = '65536'
            if test_size in results['operations']['reduce']:
                reduce_lat = results['operations']['reduce'][test_size]['latency_us']
                allreduce_lat = results['operations']['allreduce'][test_size]['latency_us']
                overhead = ((allreduce_lat / reduce_lat) - 1) * 100
                print(f"  Allreduce overhead vs Reduce (64KB): {overhead:.1f}%")


if __name__ == '__main__':
    main()
