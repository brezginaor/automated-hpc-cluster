#!/bin/bash
#SBATCH --job-name=multi-node-test
#SBATCH --partition=debug
#SBATCH --nodes=4
#SBATCH --ntasks=4
#SBATCH --ntasks-per-node=1
#SBATCH --time=00:02:00
#SBATCH --output=multi-node-%j.log

srun --chdir=/tmp hostname
