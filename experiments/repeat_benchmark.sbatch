#!/bin/bash
#SBATCH --job-name=pi-repeat
#SBATCH --partition=debug
#SBATCH --nodes=1
#SBATCH --ntasks=2
#SBATCH --time=00:10:00
#SBATCH --output=repeat-%j.log

cd "$SLURM_SUBMIT_DIR"
python3 run_benchmark.py
