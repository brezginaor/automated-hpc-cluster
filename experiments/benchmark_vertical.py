import csv
import re
import statistics
import subprocess
import time
from pathlib import Path
from html import escape

OUTPUT = Path(__file__).resolve().parent
REPEATS = 3
EXPECTED_CHECKSUM = 101550593

TESTS = [
    {
        "name": "small_1",
        "label": "small / 1 CPU",
        "node": "brezgina-worker-1",
        "flavor": "m1.small",
        "tasks": 1,
    },
    {
        "name": "medium_1",
        "label": "medium / 1 CPU",
        "node": "brezgina-worker-4",
        "flavor": "m1.medium",
        "tasks": 1,
    },
    {
        "name": "medium_2",
        "label": "medium / 2 CPU",
        "node": "brezgina-worker-4",
        "flavor": "m1.medium",
        "tasks": 2,
    },
]

FIELDS = [
    "repeat", "scenario", "flavor", "node", "tasks",
    "wall_time_sec", "max_compute_sec",
    "other_time_sec", "checksum",
]

measurements = []


def save_measurements():
    with (OUTPUT / "vertical_measurements.csv").open(
        "w", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(measurements)


def create_chart(filename, title, labels, values, unit):
    width, height = 750, 380
    bottom = 300
    chart_height = 220
    max_value = max(values) * 1.2

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="375" y="35" text-anchor="middle" '
        f'font-size="21" font-family="sans-serif">'
        f'{escape(title)}</text>',
        f'<line x1="65" y1="{bottom}" x2="710" '
        f'y2="{bottom}" stroke="#444"/>',
    ]

    for i, (label, value) in enumerate(zip(labels, values)):
        x = 105 + i * 205
        h = value / max_value * chart_height
        y = bottom - h

        parts.extend([
            f'<rect x="{x}" y="{y:.1f}" '
            f'width="120" height="{h:.1f}" '
            f'rx="4" fill="#4778b5"/>',
            f'<text x="{x + 60}" y="{y - 10:.1f}" '
            f'text-anchor="middle" font-size="17" '
            f'font-family="sans-serif">'
            f'{value:.2f} {escape(unit)}</text>',
            f'<text x="{x + 60}" y="327" '
            f'text-anchor="middle" font-size="14" '
            f'font-family="sans-serif">'
            f'{escape(label)}</text>',
        ])

    parts.extend([
        '<text x="375" y="360" text-anchor="middle" '
        'font-size="12" font-family="sans-serif" '
        'fill="#666">Median of 3 runs</text>',
        '</svg>',
    ])

    (OUTPUT / filename).write_text(
        "\n".join(parts), encoding="utf-8"
    )


for repeat in range(1, REPEATS + 1):
    order = TESTS if repeat % 2 else list(reversed(TESTS))

    for test in order:
        cmd = [
            "srun",
            "--chdir=/tmp",
            "--nodes=1",
            f"--ntasks={test['tasks']}",
            f"--ntasks-per-node={test['tasks']}",
            f"--nodelist={test['node']}",
            "python3",
            "/tmp/mandelbrot_cluster.py",
            "1200", "800", "500",
        ]

        start = time.perf_counter()
        result = subprocess.run(
            cmd, capture_output=True, text=True
        )
        wall_time = time.perf_counter() - start

        if result.returncode != 0:
            raise RuntimeError(
                f"Slurm failed:\n{result.stderr}"
            )

        pattern = (
            r"node=(\S+)\s+"
            r"rank=(\d+)/(\d+)\s+"
            r"rows=(\S+)\s+"
            r"checksum=(\d+)\s+"
            r"compute_time=([\d.]+)s"
        )
        matches = re.findall(pattern, result.stdout)

        checksums = [int(m[4]) for m in matches]
        compute_times = [float(m[5]) for m in matches]
        ranks = {int(m[1]) for m in matches}

        if (
            len(matches) != test["tasks"]
            or ranks != set(range(test["tasks"]))
            or any(m[0] != test["node"] for m in matches)
            or any(int(m[2]) != test["tasks"] for m in matches)
            or sum(checksums) != EXPECTED_CHECKSUM
        ):
            raise RuntimeError(
                f"Incorrect calculation:\n{result.stdout}"
            )

        max_compute = max(compute_times)

        row = {
            "repeat": repeat,
            "scenario": test["name"],
            "flavor": test["flavor"],
            "node": test["node"],
            "tasks": test["tasks"],
            "wall_time_sec": round(wall_time, 4),
            "max_compute_sec": max_compute,
            "other_time_sec": round(
                wall_time - max_compute, 4
            ),
            "checksum": sum(checksums),
        }

        measurements.append(row)
        save_measurements()

        print(
            f"Repeat {repeat}/{REPEATS}: "
            f"{test['name']}, "
            f"total={wall_time:.2f}s, "
            f"compute={max_compute:.2f}s, "
            f"checksum=OK",
            flush=True,
        )


summary = []

for test in TESTS:
    rows = [
        r for r in measurements
        if r["scenario"] == test["name"]
    ]

    wall_times = [r["wall_time_sec"] for r in rows]
    compute_times = [
        r["max_compute_sec"] for r in rows
    ]

    summary.append({
        "scenario": test["name"],
        "flavor": test["flavor"],
        "tasks": test["tasks"],
        "median_sec": statistics.median(wall_times),
        "mean_sec": statistics.mean(wall_times),
        "std_sec": statistics.stdev(wall_times),
        "median_compute_sec": statistics.median(
            compute_times
        ),
    })


medium_baseline = summary[1]["median_sec"]

for row in summary:
    if row["flavor"] == "m1.medium":
        row["speedup_vs_medium_1"] = (
            medium_baseline / row["median_sec"]
        )
    else:
        row["speedup_vs_medium_1"] = ""


with (OUTPUT / "vertical_summary.csv").open(
    "w", newline=""
) as f:
    writer = csv.DictWriter(
        f, fieldnames=summary[0].keys()
    )
    writer.writeheader()
    writer.writerows(summary)


create_chart(
    "vertical_time.svg",
    "Mandelbrot: execution time",
    [t["label"] for t in TESTS],
    [r["median_sec"] for r in summary],
    "s",
)

create_chart(
    "vertical_speedup.svg",
    "m1.medium: parallel speedup",
    ["1 process", "2 processes"],
    [
        1.0,
        summary[2]["speedup_vs_medium_1"],
    ],
    "x",
)


print("\n=== FINAL RESULTS ===")

for row in summary:
    print(
        f"{row['scenario']}: "
        f"median={row['median_sec']:.2f}s, "
        f"mean={row['mean_sec']:.2f}s, "
        f"std={row['std_sec']:.2f}s"
    )

speedup = summary[2]["speedup_vs_medium_1"]
print(f"\nMedium speedup: {speedup:.2f}x")
print(f"Medium efficiency: {speedup / 2 * 100:.1f}%")
print("\nCSV and SVG files saved to experiments/")
