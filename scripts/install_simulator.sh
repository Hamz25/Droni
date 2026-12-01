#!/usr/bin/env bash
set -euo pipefail
# Run from repository root in an activated Python 3.11 virtual environment.
rev=3d7b12edd4915a27e6cec9f2c0eb4b5479f7735e
if [ ! -d vendor/gym-pybullet-drones/.git ]; then
  mkdir -p vendor
  git clone https://github.com/utiasDSL/gym-pybullet-drones.git vendor/gym-pybullet-drones
fi
git -C vendor/gym-pybullet-drones checkout "$rev"
# We use BaseRLAviary only. Avoid installing unused PyTorch/SB3 dependencies.
python -m pip install --no-deps -e vendor/gym-pybullet-drones
