import csv
import math
import re
import statistics
import subprocess
import time
from pathlib import Path

results = []

for repeat in range(1, 6):
    # Чередуем порядок запусков для уменьшения влияния нагрузки
    order = (1, 2) if repeat % 2 else (2, 1)

    for tasks in order:
        start = time.perf_counter()

        process = subprocess.run(
            ["srun", "-n", str(tasks), "python3", "calculate_pi.py"],
            capture_output=True,
            text=True,
            check=True,
        )

        elapsed = time.perf_counter() - start

        partials = [
            float(value)
            for value in re.findall(
                r"partial result\s*=\s*([0-9.]+)",
                process.stdout,
            )
        ]

        if len(partials) != tasks:
            raise RuntimeError(f"Expected {tasks} partial results")

        pi_value = sum(partials)

        if abs(pi_value - math.pi) > 1e-7:
            raise RuntimeError(f"Incorrect pi: {pi_value}")

        results.append((repeat, tasks, elapsed, pi_value))

        print(
            f"Run {repeat}, tasks={tasks}: "
            f"{elapsed:.3f} s, pi={pi_value:.10f}",
            flush=True,
        )

with open("measurements.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["repeat", "tasks", "time_sec", "pi"])
    writer.writerows(results)

means = {}
stds = {}

for tasks in (1, 2):
    times = [r[2] for r in results if r[1] == tasks]
    means[tasks] = statistics.mean(times)
    stds[tasks] = statistics.stdev(times)

speedup = means[1] / means[2]
efficiency = speedup / 2 * 100

with open("summary.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["tasks", "mean_sec", "std_sec", "speedup", "efficiency_percent"])
    for tasks in (1, 2):
        writer.writerow([
            tasks, means[tasks], stds[tasks],
            means[1] / means[tasks],
            means[1] / means[tasks] / tasks * 100,
        ])

print("\n=== SUMMARY ===")
print(f"1 task:  {means[1]:.3f} ± {stds[1]:.3f} s")
print(f"2 tasks: {means[2]:.3f} ± {stds[2]:.3f} s")
print(f"Speedup: {speedup:.3f}x")
print(f"Efficiency: {efficiency:.1f}%")

# График SVG без дополнительных библиотек
max_time = max(means.values())
bars = ""

for i, tasks in enumerate((1, 2)):
    y = 85 + i * 85
    width = 390 * means[tasks] / max_time
    bars += (
        f'<text x="25" y="{y+28}" font-size="19">'
        f'{tasks} process(es)</text>'
        f'<rect x="175" y="{y}" width="{width:.1f}" '
        f'height="42" fill="#4f83cc" rx="5"/>'
        f'<text x="{185+width:.1f}" y="{y+28}" '
        f'font-size="18">{means[tasks]:.3f} s</text>'
    )

svg = (
    '<svg xmlns="http://www.w3.org/2000/svg" '
    'width="750" height="290" viewBox="0 0 750 290">'
    '<rect width="750" height="290" fill="white"/>'
    '<text x="25" y="42" font-size="24" font-weight="bold">'
    'Mean execution time (5 runs)</text>'
    + bars +
    f'<text x="25" y="275" font-size="17">'
    f'Speedup: {speedup:.2f}x | Efficiency: {efficiency:.1f}%'
    '</text></svg>'
)

Path("benchmark.svg").write_text(svg)
