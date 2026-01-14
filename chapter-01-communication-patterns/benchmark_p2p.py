#!/usr/bin/env python3
"""
MPI Point-to-Point Communication Benchmarks
Chapter 1: MPI Communication Patterns

Tests:
1. Ping-pong latency (blocking)
2. Ping-pong latency (non-blocking)
3. Bandwidth sweep
4. Sendrecv performance

Run: mpirun -np 2 --hostfile hostfile python benchmark_p2p.py
"""

from mpi4py import MPI
import numpy as np
import json
from datetime import datetime

# Configuration
WARMUP_ITERATIONS = 100
LATENCY_ITERATIONS = 10000
BANDWIDTH_ITERATIONS = 100
MESSAGE_SIZES = [0, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024,
                 2048, 4096, 8192, 16384, 32768, 65536,
                 131072, 262144, 524288, 1048576,
                 2097152, 4194304, 8388608, 16777216, 33554432, 67108864]

def ping_pong_blocking(comm, size_bytes, iterations):
    """
    Classic ping-pong test using blocking Send/Recv.
    Measures round-trip time / 2 for latency.
    """
    rank = comm.Get_rank()

    if size_bytes > 0:
        send_buf = np.ones(size_bytes, dtype='B')
        recv_buf = np.empty(size_bytes, dtype='B')
    else:
        send_buf = np.array([], dtype='B')
        recv_buf = np.array([], dtype='B')

    # Warmup
    for _ in range(min(WARMUP_ITERATIONS, iterations // 10)):
        if rank == 0:
            comm.Send(send_buf, dest=1, tag=0)
            comm.Recv(recv_buf, source=1, tag=0)
        else:
            comm.Recv(recv_buf, source=0, tag=0)
            comm.Send(send_buf, dest=0, tag=0)

    comm.Barrier()

    # Timed iterations
    start = MPI.Wtime()
    for _ in range(iterations):
        if rank == 0:
            comm.Send(send_buf, dest=1,tag=0)
            comm.Recv(recv_buf, source=1, tag=0)
        else: 
            comm.Recv(recv_buf, source=0, tag=0)
            comm.Send(send_buf, dest=0, tag=0)

    end=MPI.Wtime()

    # Each iteration is a round trip, latency = RTT / 2
    elapsed = end - start
    latency = elapsed / (2 * iterations) # seconds per one-way message

    return latency


def ping_pong_nonblocking(comm, size_bytes, iterations):
    """
    Ping-pong using non-blocking Isend/Irecv.
    """
    rank = comm.Get_rank()

    if size_bytes > 0:
        send_buf = np.ones(size_bytes, dtype='B')
        recv_buf = np.empty(size_bytes, dtype='B')
    else:
        send_buf = np.array([], dtype='B')
        recv_buf = np.array([], dtype='B')

    # Warmup
    for _ in range(min(WARMUP_ITERATIONS, iterations // 10)):
        if rank == 0:
            req = comm.Isend(send_buf, dest=1, tag=0)
            req.Wait()
            req = comm.Irecv(recv_buf, source=1, tag=0)
            req.Wait()
        else:
            req = comm.Irecv(recv_buf, source=0, tag=0)
            req.Wait()
            req = comm.Isend(send_buf, dest=0, tag=0)
            req.Wait()

    comm.Barrier()

    # Timed iterations
    start = MPI.Wtime()
    for _ in range(iterations):
        if rank == 0:
            req_s = comm.Isend(send_buf, dest=1, tag=0)
            req_s.Wait()
            req_r = comm.Irecv(recv_buf, source=1, tag=0)
            req_r.Wait()
        else:
            req_r = comm.Irecv(recv_buf, source=0, tag=0)
            req_r.Wait()
            req_s = comm.Isend(send_buf, dest=0, tag=0)
            req_s.Wait()
    end = MPI.Wtime()

    elapsed = end - start
    latency = elapsed / (2 * iterations)

    return latency


def ping_pong_sendrecv(comm, size_bytes, iterations):
    """
    Ping-pong using Sendrecv (simultaneous send and receive).
    """
    rank = comm.Get_rank()
    partner = 1 - rank # 0 <-> 1

    if size_bytes > 0:
        send_buf = np.ones(size_bytes, dtype='B')
        recv_buf = np.empty(size_bytes, dtype='B')
    else:
        send_buf = np.array([], dtype='B')
        recv_buf = np.array([], dtype='B')

    # Warmup
    for _ in range(min(WARMUP_ITERATIONS, iterations // 10)):
        comm.Sendrecv(send_buf, dest=partner, sendtag=0,
                      recvbuf=recv_buf, source=partner, recvtag=0)
    
    comm.Barrier()
    
    # Timed iterations - each Sendrecv is one exchange
    start = MPI.Wtime()
    for _ in range(iterations):
        comm.Sendrecv(send_buf, dest=partner, sendtag=0,
                      recvbuf=recv_buf, source=partner, recvtag=0)
    end = MPI.Wtime()
    
    elapsed = end - start
    latency = elapsed / iterations  # Each sendrecv is one message each direction
    
    return latency
        
            
def calculate_bandwidth(size_bytes, latency):
    """Calculate bandwidth in GB/s from message size and latency."""
    if latency > 0 and size_bytes > 0:
        return (size_bytes / latency) / 1e9 # GB/s
    return 0.0


def run_latency_test(comm):
        """Run latency test with small messages."""
        rank = comm.Get_rank()
        results = {}

        small_sizes = [0, 1, 4, 8, 16, 32, 64, 128, 256, 512, 1024]

        for size in small_sizes:
                lat_blocking = ping_pong_blocking(comm, size, LATENCY_ITERATIONS)
                lat_nonblock = ping_pong_nonblocking(comm, size, LATENCY_ITERATIONS)
                lat_sendrecv = ping_pong_sendrecv(comm, size, LATENCY_ITERATIONS)

                if rank == 0:
                    results[size] = {
                        'blocking_us': lat_blocking * 1e6,
                        'nonblocking_us': lat_nonblock * 1e6,
                        'sendrecv_us': lat_sendrecv * 1e6
                    }
                    print(f"  Size {size:6d} B: blocking={lat_blocking*1e6:8.2f} μs, "
                              f"nonblock={lat_nonblock*1e6:8.2f} μs, "
                              f"sendrecv={lat_sendrecv*1e6:8.2f} μs")

        return results


def run_bandwidth_test(comm):
    """Run bandwidth test with varying message sizes."""
    rank = comm.Get_rank()
    results = {}

    # Adjust iterations based on message size
    for size in MESSAGE_SIZES:
        if size < 1024:
            iters = BANDWIDTH_ITERATIONS * 100
        elif size < 65536:
            iters = BANDWIDTH_ITERATIONS * 10
        elif size < 1048576:
            iters = BANDWIDTH_ITERATIONS
        else:
            iters = max(10, BANDWIDTH_ITERATIONS // 10)

        latency = ping_pong_blocking(comm, size, iters)
        bandwidth = calculate_bandwidth(size, latency)

        if rank == 0:
            results[size] = {
                'latency_us': latency * 1e6,
                'bandwidth_gbps': bandwidth
            }

            if size < 1024:
                size_str = f"{size} B"
            elif size < 1048576:
                size_str = f"{size/1024:.0f} KB"
            else:
                size_str = f"{size/1048576:.0f} MB"
            
            print(f"  Size {size_str:>8}: latency={latency*1e6:10.2f} μs, "
                  f"bandwidth={bandwidth:8.4f} GB/s")
    
    return results 


def main():
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()
    
    if size != 2:
        if rank == 0:
            print("Error: This benchmark requires exactly 2 MPI processes")
            print("Usage: mpirun -np 2 python benchmark_p2p.py")
        return

    # Get processor names for documentation
    proc_name = MPI.Get_processor_name()
    all_names = comm.gather(proc_name, root=0)

    if rank == 0:
        print("=" * 70)
        print("MPI Point-to-Point Communication Benchmark")
        print("=" * 70)
        print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"MPI Implementation: {MPI.Get_library_version()[:50]}...")
        print(f"Processes: {size}")
        print(f"  Rank 0: {all_names[0]}")
        print(f"  Rank 1: {all_names[1]}")
        print(f"Iterations: {LATENCY_ITERATIONS} (latency), {BANDWIDTH_ITERATIONS} (bandwidth)")
        print()
    
    # Run latency tests
    if rank == 0:
        print("-" * 70)
        print("LATENCY TEST (small messages)")
        print("-" * 70)
    
    latency_results = run_latency_test(comm)

    # Run bandwidth tests
    if rank == 0:
        print()
        print("-" * 70)
        print("BANDWIDTH TEST (message size sweep)")
        print("-" * 70)
    
    bandwidth_results = run_bandwidth_test(comm)
    
    # Save results
    if rank == 0:
        results = {
            'metadata': {
                'date': datetime.now().isoformat(),
                'mpi_version': MPI.Get_library_version(),
                'num_processes': size,
                'hosts': all_names,
                'latency_iterations': LATENCY_ITERATIONS,
                'bandwidth_iterations': BANDWIDTH_ITERATIONS
            },
            'latency': latency_results,
            'bandwidth': bandwidth_results
        }
        
        # Convert int keys to strings for JSON
        results['latency'] = {str(k): v for k, v in results['latency'].items()}
        results['bandwidth'] = {str(k): v for k, v in results['bandwidth'].items()}
        
        with open('results/p2p_results.json', 'w') as f:
            json.dump(results, f, indent=2)
        
        print()
        print("=" * 70)
        print("Results saved to results/p2p_results.json")
        print("=" * 70)
        
        # Summary
        print()
        print("SUMMARY")
        print("-" * 70)
        zero_lat = latency_results.get(0, {}).get('blocking_us', 0)
        max_bw = max(r['bandwidth_gbps'] for r in bandwidth_results.values())
        max_bw_size = max(bandwidth_results.keys(), 
                         key=lambda k: bandwidth_results[k]['bandwidth_gbps'])
        
        print(f"Zero-byte latency (blocking): {zero_lat:.2f} μs")
        print(f"Peak bandwidth: {max_bw:.4f} GB/s at {max_bw_size/1048576:.0f} MB")
        
        # Estimate theoretical limits
        print()
        print("Network characteristics:")
        if zero_lat < 5:
            print("  - Very low latency: likely shared memory or fast interconnect")
        elif zero_lat < 50:
            print("  - Low latency: typical for local Ethernet")
        else:
            print("  - Higher latency: may indicate network hops or congestion")
        
        if max_bw > 10:
            print("  - High bandwidth: likely 100GbE or InfiniBand")
        elif max_bw > 1:
            print("  - Good bandwidth: typical 10GbE performance")
        else:
            print("  - Moderate bandwidth: typical 1GbE performance")


if __name__ == '__main__':
    main()