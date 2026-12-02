import os

rank = int(os.environ["SLURM_PROCID"])
tasks = int(os.environ["SLURM_STEP_NUM_TASKS"])

N = 20_000_000
start = N * rank // tasks
end = N * (rank + 1) // tasks

result = 0.0

for i in range(start, end):
    x = (i + 0.5) / N
    result += 4.0 / (1.0 + x * x)

print(f"Task {rank}: partial result = {result / N:.10f}")
