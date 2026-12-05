import csv
import math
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
REPEATS = 5
OUTPUT = Path(__file__).resolve().parent

measurements = []

# Чередуем порядок испытаний, чтобы уменьшить влияние
# прогрева процессоров и фоновой нагрузки.
for repeat in range(1, REPEATS + 1):
    order = range(1, 5) if repeat % 2 else range(4, 0, -1)

    for n in order:
        cmd = [
            "srun",
            "--chdir=/tmp",
            "-N", str(n),
            "-n", str(n),
            "--ntasks-per-node=1",
            "--nodelist=" + ",".join(NODES[:n]),
            "python3", "/tmp/calculate_pi.py",
        ]

        start = time.perf_counter()
        result = subprocess.run(cmd, capture_output=True, text=True)
        elapsed = time.perf_counter() - start

        if result.returncode != 0:
            raise RuntimeError(result.stderr)

        partials = [
            float(x)
            for x in re.findall(
                r"partial result\s*=\s*([0-9.]+)",
                result.stdout,
            )
        ]

        pi_value = sum(partials)

        if len(partials) != n or abs(pi_value - math.pi) > 1e-6:
            raise RuntimeError(
                f"Incorrect result for {n} nodes: "
                f"{len(partials)} tasks, pi={pi_value}"
            )

        measurements.append({
            "repeat": repeat,
            "nodes": n,
            "time_sec": elapsed,
            "pi": pi_value,
        })

        print(
            f"Repeat {repeat}/{REPEATS}, "
            f"nodes={n}, time={elapsed:.3f}s, "
            f"pi={pi_value:.10f}",
            flush=True,
        )

with (OUTPUT / "multinode_measurements.csv").open("w", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=["repeat", "nodes", "time_sec", "pi"]
    )
    writer.writeheader()
    writer.writerows(measurements)

means = {
    n: statistics.mean(
        x["time_sec"] for x in measurements if x["nodes"] == n
    )
    for n in range(1, 5)
}

with (OUTPUT / "multinode_summary.csv").open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow([
        "nodes", "mean_sec", "std_sec",
        "speedup", "efficiency_percent"
    ])

    for n in range(1, 5):
        times = [
            x["time_sec"] for x in measurements if x["nodes"] == n
        ]
        speedup = means[1] / means[n]
        efficiency = speedup / n * 100

        writer.writerow([
            n,
            means[n],
            statistics.stdev(times),
            speedup,
            efficiency,
        ])

        print(
            f"{n} nodes: mean={means[n]:.3f}s, "
            f"speedup={speedup:.2f}x, "
            f"efficiency={efficiency:.1f}%"
        )
