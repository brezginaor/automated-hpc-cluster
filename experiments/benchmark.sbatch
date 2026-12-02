#!/bin/bash
#SBATCH --job-name=pi-benchmark
#SBATCH --partition=debug
#SBATCH --nodes=1
#SBATCH --ntasks=2
#SBATCH --time=00:05:00
#SBATCH --output=benchmark-%j.log

cd "$SLURM_SUBMIT_DIR"

echo "=== Experiment 1: One task ==="
time srun -n 1 python3 calculate_pi.py

echo "=== Experiment 2: Two tasks ==="
time srun -n 2 python3 calculate_pi.py
