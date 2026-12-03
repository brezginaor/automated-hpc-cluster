import os
import socket
import sys
import time

width = int(sys.argv[1]) if len(sys.argv) > 1 else 1200
height = int(sys.argv[2]) if len(sys.argv) > 2 else 800
max_iter = int(sys.argv[3]) if len(sys.argv) > 3 else 500

rank = int(os.environ.get("SLURM_PROCID", "0"))
tasks = int(os.environ.get("SLURM_STEP_NUM_TASKS",
                           os.environ.get("SLURM_NTASKS", "1")))

# Cyclic distribution for better load balancing
rows = range(rank, height, tasks)

start = time.perf_counter()
checksum = 0

for y in rows:
    cy = -1.25 + 2.5 * y / (height - 1)

    for x in range(width):
        cx = -2.0 + 3.0 * x / (width - 1)

        zr = 0.0
        zi = 0.0
        iterations = 0

        while iterations < max_iter:
            zr2 = zr * zr
            zi2 = zi * zi

            if zr2 + zi2 > 4.0:
                break

            zi = 2.0 * zr * zi + cy
            zr = zr2 - zi2 + cx
            iterations += 1

        checksum += iterations

elapsed = time.perf_counter() - start

print(
    f"node={socket.gethostname()} "
    f"rank={rank}/{tasks} "
    f"rows={rank}::{tasks} "
    f"checksum={checksum} "
    f"compute_time={elapsed:.3f}s",
    flush=True,
)
