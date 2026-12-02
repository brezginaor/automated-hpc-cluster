#!/bin/bash
#SBATCH --job-name=queue-test
#SBATCH --partition=debug
#SBATCH --array=1-4
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=256M
#SBATCH --output=queue-%A_%a.log

echo "Task $SLURM_ARRAY_TASK_ID started on $(hostname)"
sleep 40
echo "Task $SLURM_ARRAY_TASK_ID finished"
