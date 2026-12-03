import csv
import re
import statistics
import subprocess
import time
from pathlib import Path

NODES = [
    "brezgina",
    "brezgina-worker-1",
    "brezgina-worker-2",
    "brezgina-worker-3",
]

REPEATS = 3
EXPECTED_CHECKSUM = 101550593
OUTPUT = Path(__file__).resolve().parent

measurements = []

for repeat in range(1, REPEATS + 1):
    order = [1, 2, 3, 4] if repeat % 2 else [4, 3, 2, 1]

    for n in order:
        cmd = [
            "srun",
            "--chdir=/tmp",
            f"--nodes={n}",
            f"--ntasks={n}",
            "--ntasks-per-node=1",
            "--nodelist=" + ",".join(NODES[:n]),
            "python3", "/tmp/mandelbrot_cluster.py",
            "1200", "800", "500",
        ]

        start = time.perf_counter()
        result = subprocess.run(cmd, capture_output=True, text=True)
        wall_time = time.perf_counter() - start

        if result.returncode != 0:
            raise RuntimeError(result.stderr)

        checksums = [
            int(x) for x in re.findall(
                r"checksum=(\d+)", result.stdout
            )
        ]
        compute_times = [
            float(x) for x in re.findall(
                r"compute_time=([\d.]+)s", result.stdout
            )
        ]

        if len(checksums) != n or sum(checksums) != EXPECTED_CHECKSUM:
            raise RuntimeError(
                f"Invalid result for {n} nodes:\n{result.stdout}"
            )

        row = {
            "repeat": repeat,
            "nodes": n,
            "wall_time_sec": wall_time,
            "max_compute_sec": max(compute_times),
            "checksum": sum(checksums),
        }
        measurements.append(row)

        print(
            f"Repeat {repeat}/{REPEATS}, "
            f"nodes={n}, "
            f"total={wall_time:.2f}s, "
            f"compute={max(compute_times):.2f}s",
            flush=True,
        )

        with (OUTPUT / "mandelbrot_measurements.csv").open(
            "w", newline=""
        ) as f:
            writer = csv.DictWriter(f, fieldnames=row.keys())
            writer.writeheader()
            writer.writerows(measurements)

medians = {
    n: statistics.median(
        x["wall_time_sec"]
        for x in measurements if x["nodes"] == n
    )
    for n in range(1, 5)
}

with (OUTPUT / "mandelbrot_summary.csv").open(
    "w", newline=""
) as f:
    writer = csv.writer(f)
    writer.writerow([
        "nodes", "median_sec", "mean_sec", "speedup", "efficiency_percent"
    ])

    for n in range(1, 5):
        times = [
            x["wall_time_sec"]
            for x in measurements if x["nodes"] == n
        ]
        speedup = medians[1] / medians[n]
        efficiency = 100 * speedup / n

        writer.writerow([
            n, medians[n], statistics.mean(times),
            speedup, efficiency
        ])

        print(
            f"{n} nodes: median={medians[n]:.2f}s, "
            f"speedup={speedup:.2f}x, "
            f"efficiency={efficiency:.1f}%"
        )
