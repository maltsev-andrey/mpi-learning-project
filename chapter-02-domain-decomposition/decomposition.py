#!/usr/bin/env python3
"""
Domain Decomposition Utilities
Chapter 2: Domain Decomposition Strategies

Provides functions for 1D and 2D domain decomposition with MPI.
"""

from mpi4py import MPI
import numpy as np
from dataclasses import dataclass
from typing import Tuple, Dict, Optional


@dataclass
class DecompositionInfo:
    """Information about local domain decomposition."""
    # Global problem size
    global_nx: int
    global_ny: int

    # Process grid
    px: int # process in x direction
    py: int # process in e direction

    # M y position in grid
    coords: Tuple[int, int] # (py_coord, px_coord)

    # Local domain size (without ghost)
    local_nx: int
    local_ny: int

    # Global indices of local domain
    global_start_x: int
    global_start_y: int
    global_end_x: int
    global_end_y: int

    # Neighbor ranks (MPI.PROC_NULL for boundaries)
    neighbors: Dict[str, int]

    # Cartesian communicator
    cart_comm: MPI.Cartcomm

def compute_division(n: int, num_procs: int, my_idx: int) -> Tuple[int, int, int]:
    """
    Divide n points among num_procs processes.
    
    Returns:
        (local_n, start, end) for process my_idx
    """
    base = n // num_procs
    remainder = n % num_procs

    if my_idx < remainder:
        local_n = base + 1
        start = my_idx * (base + 1)
    else:
        local_n = base
        start = remainder * (base + 1) + (my_idx - remainder) * base

    end = start + local_n
    return local_n, start, end

def create_decomposition(comm: MPI.Comm, 
                         global_nx: int, 
                         global_ny: int,
                         px: Optional[int] = None,
                         py: Optional[int] = None) -> DecompositionInfo:
    """
    Create domain decomposition for 2D grid.
    
    Args:
        comm: MPI communicator
        global_nx: Global grid size in x (columns)
        global_ny: Global grid size in y (rows)
        px: Number of processes in x direction (auto if None)
        py: Number of processes in y direction (auto if None)
    
    Returns:
        DecompositionInfo with all decomposition details
    """    
    size = comm.Get_size()

    # Determine process grid dimension
    if px is None and py is None:
        # Auto-compute optimal dimension
        dims = MPI.Compute_dims(size, 2)
        py, px = dims[0], dims[1]
    elif px is None:
        px = size // py
    elif py is None:
        py = size // px

    if px * py != size:
        raise ValueError(f"px*py ({px} * {py} = {px*py}) must equal ({size})")

    # Create Cartesian tolopogy
    # dims = [py, px] because array is [row, col] = [y, x] 
    cart_comm = comm.Create_cart(
        dims = [py, px],
        periods = [False, False], # Non-periodic boundaries
        reorder = True
    )

    rank = cart_comm.Get_rank()
    coords = cart_comm.Get_coords(rank) # (y_coord, x_coord)

    # Compute local domain size and global indices
    local_ny, start_y, end_y = compute_division(global_ny, py, coords[0])
    local_nx, start_x, end_x = compute_division(global_nx, px, coords[1])

    # get neighbors usinf Shift
    # Shift returns (source, dest) for given direction and displacement
    north, south = cart_comm.Shift(0, 1)  # Dimension 0 (y), displacement 1
    west, east = cart_comm.Shift(1, 1)    # Dimension 1 (x), displacement 1
    
    neighbors = {
        'north': north,  # up (negative y direction in array)
        'south': south,  # down (positive y direction in array)
        'west': west,    # left (negative x direction)
        'east': east     # right (positive x direction)
    }

    return DecompositionInfo(
        global_nx = global_nx,
        global_ny=global_ny,
        px=px,
        py=py,
        coords=coords,
        local_nx=local_nx,
        local_ny=local_ny,
        global_start_x=start_x,
        global_start_y=start_y,
        global_end_x=end_x,
        global_end_y=end_y,
        neighbors=neighbors,
        cart_comm=cart_comm
    )

def create_1d_decomposition(comm: MPI.Comm,
                            global_nx: int,
                            global_ny: int,
                            split_direction: str = 'y') -> DecompositionInfo:
    """
    Create 1D (strip) decomposition.
    
    Args:
        comm: MPI communicator
        global_nx: Global grid size in x (columns)
        global_ny: Global grid size in y (rows)
        split_direction: 'y' for horizontal strips, 'x' for vertical strips
    
    Returns:
        DecompositionInfo
    """
    size = comm.Get_size()

    if split_direction == 'y':
        # Horisontal strips: split rows among processes
        return create_decomposition(comm, global_nx, global_ny, px=1, py=size)
    else:
        # Vertical strips: split columns among processes
        return create_decomposition(comm, global_nx, global_ny, px=size, py=1)


def allocate_local_array(decomp: DecompositionInfo,
                        num_ghost: int=1,
                        dtype=np.float64) -> np.ndarray:
    """
    Allocate local array with ghost cells.
    
    Args:
        decomp: Decomposition information
        num_ghosts: Number of ghost cell layers
        dtype: Data type
    
    Returns:
        Zero-initialized array of shape (local_ny + 2*ghosts, local_nx + 2*ghosts)
    """
    shape = (decomp.local_ny + 2 * num_ghost,
            decomp.local_nx + 2 * num_ghost)
    return np.zeros(shape, dtype=dtype)


def exchange_halos(u: np.ndarray,
                     decomp: DecompositionInfo,
                     num_ghost: int = 1) -> None:
    """
    Exchange halo (ghost) cells with neighbors.
    
    This function performs 4-neighbor exchange for 5-point stencil.
    Uses Sendrecv for deadlock-free communication.
    
    Args:
        u: Local array including ghost cells
        decomp: Decomposition information
        num_ghosts: Number of ghost layers (default 1)
    """
    comm = decomp.cart_comm
    neighbors = decomp.neighbors
    g = num_ghost

    ny, nx = u.shape
    inner_ny = ny - 2 * g #  local_ny
    inner_nx = nx - 2 * g # local_nx

    # North-South exchange (rows)
    # Send my first real row to north, receive from south into last ghost row
    send_north = u[g, :].copy() # First real row
    recv_south = np.empty(nx, dtype=u.dtype)

    comm.Sendrecv(send_north, dest=neighbors['north'], sendtag=0,
                 recvbuf=recv_south, source=neighbors['south'], recvtag=0)

    if neighbors['south'] != MPI.PROC_NULL:
        u[-g, :] = recv_south # Last qhost row

    # Send my last real row to south, receive from north into first ghost row
    send_south = u[-g-1, :].copy() # Last real row
    recv_north = np.empty(nx, dtype=u.dtype)

    comm.Sendrecv(send_south, dest=neighbors['south'], sendtag=1,
                 recvbuf=recv_north, source=neighbors['north'], recvtag=1)

    if neighbors['north'] != MPI.PROC_NULL:
        u[g-1, :] = recv_north # First ghost row(index 0 for g=1)

    # West-East exchange (columns)
    # Send my first real column to west, receive from east into last ghost column
    send_west = u[:, g].copy()  # First real column
    recv_east = np.empty(ny, dtype=u.dtype)
    
    comm.Sendrecv(send_west, dest=neighbors['west'], sendtag=2,
                  recvbuf=recv_east, source=neighbors['east'], recvtag=2)
    
    if neighbors['east'] != MPI.PROC_NULL:
        u[:, -g] = recv_east  # Last ghost column
    
    # Send my last real column to east, receive from west into first ghost column
    send_east = u[:, -g-1].copy()  # Last real column
    recv_west = np.empty(ny, dtype=u.dtype)
    
    comm.Sendrecv(send_east, dest=neighbors['east'], sendtag=3,
                  recvbuf=recv_west, source=neighbors['west'], recvtag=3)
    
    if neighbors['west'] != MPI.PROC_NULL:
        u[:, g-1] = recv_west  # First ghost column


def exchange_halos_nonblocking(u: np.ndarray,
                              decomp: DecompositionInfo,
                              num_ghost: int=1) -> None:
    """
    Non-blocking halo exchange - allows overlap with computation.
    
    Returns list of requests that must be waited on before using ghost data.
    """  
    comm = decomp.cart_comm
    neighbors = decomp.neighbors
    g = num_ghost

    ny, nx = u.shape
    requests = []

    # Persistent buffer for receives
    recv_north = np.empty(nx, dtype=u.dtype)
    recv_south = np.empty(nx, dtype=u.dtype)
    recv_west = np.empty(ny, dtype=u.dtype)
    recv_east = np.empty(ny, dtype=u.dtype)

    # Post all receive first
    if neighbors['north'] != MPI.PROC_NULL:
        requests.append(comm.Irecv(recv_north, source=neighbors['north'], tag=1))
    if neighbors['south'] != MPI.PROC_NULL:
        requests.append(comm.Irecv(recv_south, source=neighbors['south'], tag=0))
    if neighbors['west'] != MPI.PROC_NULL:
        requests.append[comm.Irecv(recv_west, source=neighbors['west'], tag=3)]
    if neighbors['east'] != MPI.PROC_NULL:
        requests.append(comm.Irecv(recv_east, source=neighbors['east'], tag=2))

    # Post all sends
    if neighbors['north'] != MPI.PROC_NULL:
        requests.append(comm.Isend(u[g, :].copy(), dest=neighbors['north'], tag=0))
    if neighbors['south'] != MPI.PROC_NULL:
        requests.append(comm.Isend(u[-g-1, :].copy(), dest=neighbors['south'], tag=1))
    if neighbors['west'] != MPI.PROC_NULL:
        requests.append(comm.Isend(u[:, g].copy(), dest=neighbors['west'], tag=2))
    if neighbors['east'] != MPI.PROC_NULL:
        requests.append(comm.Isend(u[:, -g-1].copy(), dest=neighbors['east'], tag=3))
    
    # Wait for all communications
    MPI.Request.Waitall(requests)
    
    # Copy received data into ghost regions
    if neighbors['north'] != MPI.PROC_NULL:
        u[g-1, :] = recv_north
    if neighbors['south'] != MPI.PROC_NULL:
        u[-g, :] = recv_south
    if neighbors['west'] != MPI.PROC_NULL:
        u[:, g-1] = recv_west
    if neighbors['east'] != MPI.PROC_NULL:
        u[:, -g] = recv_east


def gather_global_array(local_u: np.ndarray,
                       decomp: DecompositionInfo,
                       num_ghost: int=1,
                       root: int=0) -> Optional[np.ndarray]:
    """
    Gather local arrays to form global array on root process.
    
    Args:
        local_u: Local array with ghost cells
        decomp: Decomposition information
        num_ghosts: Number of ghost layers
        root: Rank to gather to
    
    Returns:
        Global array on root, None on other ranks
    """
    comm = decomp.cart_comm
    rank = comm.Get_rank()
    size = comm.Get_size()
    g = num_ghost

    # Extract interior sizes and data
    interior = local_u[g:-g, g:-g].copy()

    # Gather all interiror sizes and data
    all_interiors = comm.gather(interior, root=root)
    all_decomps = comm.gather(decomp, root=root)

    if rank == root:
        # Reconstruct global array
        global_u = np.zeros((decomp.global_ny, decomp.global_nx), dtype=local_u.dtype)

        for i, (data, dec) in enumerate(zip(all_interiors, all_decomps)):
            sy, ey = dec.global_start_y, dec.global_end_y
            sx, ex = dec.global_start_x, dec.global_end_x
            global_u[sy:ey, sx:ex] = data

        return global_u

    return None


def print_decomposition_info(decomp: DecompositionInfo) -> None:
    """Print decomposition information for debugging."""
    comm = decomp.cart_comm
    rank = comm.Get_rank()

    print(f"Rank {rank}: coords={decomp.coords}, "
          f"local_size=({decomp.local_ny}, {decomp.local_nx}), "
          f"global_range=[{decomp.global_start_y}:{decomp.global_end_y}, "
          f"{decomp.global_start_x}:{decomp.global_end_x}], "
          f"neighbors={decomp.neighbors}")

def get_communication_volume(decomp: DecompositionInfo,
                            dtype_size: int=8) -> Dict[str, int]:
    """
    Calculate communication volume per iteration.
    
    Args:
        decomp: Decomposition information
        dtype_size: Size of data type in bytes (8 for float64)
    
    Returns:
        Dictionary with communication statistics
    """
    neighbors = decomp.neighbors

    # count active neighbors
    num_neighbors = sum(1 for n in neighbors.values() if n != MPI.PROC_NULL)

    # Data sent in each direction
    ns_volume = decomp.local_nx * dtype_size # North-South (full row)
    ew_volume = decomp.local_ny * dtype_size # East-West (full-column)

    # Total per iteration (send + receive for each direction)
    total_ns = 2 * ns_volume if  neighbors['north'] != MPI.PROC_NULL or neighbors['south'] != MPI.PROC_NULL else 0
    total_ew = 2 * ew_volume if neighbors['east'] != MPI.PROC_NULL or neighbors['west'] != MPI.PROC_NULL else 0

    total_volume = 0
    if neighbors['north'] != MPI.PROC_NULL:
        total_volume += 2 * ns_volume
    if neighbors['south'] != MPI.PROC_NULL:
        total_volume += 2 * ns_volume
    if neighbors['east'] != MPI.PROC_NULL:
        total_volume += 2 * ew_volume
    if neighbors['west'] != MPI.PROC_NULL:
        total_volume += 2 * ew_volume
    
    return {
        'num_neighbors': num_neighbors,
        'row_size_bytes': ns_volume,
        'col_size_bytes': ew_volume,
        'total_bytes_per_iteration': total_volume,
        'messages_per_iteration': num_neighbors * 2  # send + recv per neighbor
    }

if __name__ == '__main__':
    # Test decomposition
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    if rank == 0:
        print(f"Testing decomposition with {size} processes")
        print("=" * 60)

    comm.Barrier()

    # Test 2D decomposition
    decomp_2d = create_decomposition(comm, global_nx=100, global_ny=100)
    print_decomposition_info(decomp_2d)

    comm.Barrier()

    if rank == 0:
        print()
        print("Communication volume analysis:")

    comm.Barrier()

    vol = get_communication_volume(decomp_2d)
    print(f"Rank {rank}: {vol}")

    comm.Barrier()

    # Test 1D decomposition
    if rank == 0:
        print()
        print("=" * 60)
        print("1D Decomposition (horizontal strips):")

    comm.Barrier()

    decomp_1d = create_1d_decomposition(comm, global_nx=100, global_ny=100, split_direction='y')
    print_decomposition_info(decomp_1d)

    vol_1d = get_communication_volume(decomp_1d)
    print(f"Rank {rank}: {vol_1d}")    