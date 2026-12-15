> M4 update: your primary training machine is now the Ubuntu server. Use [TRAIN_ON_SERVER.md](TRAIN_ON_SERVER.md). This Pi-training chapter is retained as an optional CPU-only alternative; normal companion operation uses inference only.

# Training on your Raspberry Pi 5 (4GB)

## What the server does
The Pi runs a headless PyBullet world and TensorFlow PPO. A small actor suggests actions, a critic estimates future reward, and Adam updates both. You do not need a labeled image dataset for this baseline. The simulator supplies experiences. A generation is one rollout/update; `--steps` counts environment interactions, not gradient steps or seconds.

This setup targets **64-bit Linux and Python 3.11**. Your OS is not yet known. First run `uname -m`, `python3 --version`, `free -h`, and `df -h`. ARM should report `aarch64`. A 32-bit OS is not this baseline. Do not force the pinned stack into an unsupported Python interpreter. On an OS whose default Python is newer, install an isolated Python 3.11 or use a compatible OS image; never replace the system Python. The project is tested on x86_64 in this delivery; the Pi installation is a required local check.

Use active cooling, a reliable power supply, and preferably SSD storage for repeated checkpoint writes. These are engineering recommendations for sustained training, not measured requirements of this exact workload. Raspberry Pi's official power/cooling guidance is linked in SOURCES.md. Pi's VideoCore graphics is not a CUDA device; use the CPU profile. Start with one simulator, two compute threads, 64x64 layers, rollout 512 and batch 64. Do not train while the same Pi is acting as a flight companion.

## Install from a milestone ZIP
Extract M2 or M3 and open a terminal inside its Droni directory. Commands below assume a Python 3.11 executable is already available.

```bash
sudo apt update
sudo apt install -y git build-essential python3-dev python3-venv libgl1 libglib2.0-0 tmux
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
# On the Pi, prepare/install PyBullet first using the serial-build steps below.
python -m pip install -r Brain/requirements.txt
bash scripts/install_simulator.sh
python -c "import tensorflow as tf, pybullet; print(tf.__version__); print(tf.config.list_physical_devices())"
python -m pytest -q
```

### Pi-specific PyBullet build path
The PyPI release listing checked for this delivery contains a CPython 3.11 ARM64 TensorFlow 2.16.2 wheel, but no CPython 3.11 ARM64 PyBullet 3.2.7 wheel. Wheel availability does not prove installation on your OS. For PyBullet, use the provided source-build helper **before** installing the requirements above:

```bash
python -m pip install setuptools==75.8.2 wheel==0.45.1
python scripts/build_pybullet_pi.py
python -m pip install --no-index --find-links=wheelhouse pybullet==3.2.7
python -m pip install -r Brain/requirements.txt
```

The helper downloads the official pinned sdist, verifies its published SHA-256, rejects unsafe archive paths, and changes only the compiler worker count to one. It writes build/pybullet-serial/build-record.json and places the resulting wheel in wheelhouse/. It uses gcc/g++ and the active Python environment. The serial build reduces parallel memory pressure but can take a long time and is not guaranteed to fit every 4GB setup. Source download/checksum/patch preparation was checked here; an ARM compilation was not. Keep free disk space, close background workloads, and inspect compiler errors before retrying. Use a fresh --work directory for a new build attempt. Do not copy an x86 wheel onto ARM.

The simulator is pinned to commit `3d7b12edd4915a27e6cec9f2c0eb4b5479f7735e`. Its optional PyTorch/SB3 tools are unused, so installation uses `--no-deps`. We test the imported simulator slice with the dependencies in Brain/requirements.txt; do not treat a blanket `pip check` warning about its unused dependencies as an instruction to install a second ML framework. Direct dependencies are pinned; every run also records installed package versions via importlib.metadata because transitive dependencies can vary.

TensorFlow's ARM64 pip distribution uses a third-party CPU build. Verify the pinned version installs for your exact Python/OS. If pip has no matching wheel, stop and inspect the compatibility table in the official install guide; do not silently substitute a different version and call it validated. If PyBullet compiles from source, ensure the C++ compiler is present. A build may exceed 4GB if parallel compilation is aggressive. Prefer a compatible trusted wheel or build on another ARM64 system with the same ABI and transfer the wheel. Do not download unknown binary wheels. The test environment initially lacked a Python 3.12 PyBullet wheel; Python 3.11 provided one on x86_64. This is not evidence that an ARM wheel exists.

## Check the whole training workflow first
```bash
python Brain/src/train.py --config Brain/config/smoke.json --steps 64 --out runs/smoke
python Brain/src/train.py --config Brain/config/smoke.json --steps 96 --out runs/smoke --resume
python Brain/src/evaluate.py --run runs/smoke --checkpoint best --split test --report runs/smoke/test.json
```
Smoke uses two validation worlds, two test worlds, and 1-second episodes. It tests plumbing only. It cannot produce a flight-qualified model. A final total of 96 means the resume command adds 32 steps, not 96 more.

## Start real training in a NEW run
```bash
tmux new -s droni
source .venv/bin/activate
export CUDA_VISIBLE_DEVICES=-1
export OMP_NUM_THREADS=2
python Brain/src/train.py --config Brain/config/pi5.json --steps 100000 --out runs/pi5-empty
```
Detach using Ctrl+B, then D. Reconnect with `tmux attach -t droni`. tmux survives SSH disconnection, not power loss. Stop gracefully with Ctrl+C; the process finishes the current rollout/update, validates and commits. SIGKILL or sudden power loss can discard uncommitted work. Resume with:

```bash
python Brain/src/train.py --config Brain/config/pi5.json --steps 500000 --out runs/pi5-empty --resume
```
Monitor `tail -f runs/pi5-empty/metrics.csv`, `free -h`, and on Raspberry Pi OS `vcgencmd measure_temp` / `vcgencmd get_throttled`. Reduce background applications before changing the profile. Changed config/source requires a new run. Do not routinely solve memory pressure with heavy SD-card swapping.

No honest completion-time promise is possible until you benchmark the Pi. Measure total wall time for a few generations after startup and include validation/checkpoint overhead. Approximate remaining time = remaining steps / observed end-to-end steps-per-second. Early TensorFlow tracing makes the first generation slower. Plateauing reward is not automatically success.

## Curriculum and final evaluation
Begin with pi5.json (no pillars). Review failures, returns, success and crashes. Then use pi5_obstacles.json in a **new run**. Copy the best generation ID from `catalog.json` and warm-start explicitly:

```bash
python Brain/src/train.py --config Brain/config/pi5_obstacles.json --steps 100000 --out runs/pi5-pillars --init-from runs/pi5-empty/generations/REPLACE_WITH_BEST_ID
python Brain/src/evaluate.py --run runs/pi5-pillars --checkpoint best --split test --report runs/pi5-pillars/final-test.json
```
Warm-start copies actor, critic and normalization but starts a fresh optimizer and counters. Resume restores everything inside the same experiment. Do not compare best scores across curricula. Validation seeds select models; final test seeds must not be used repeatedly for tuning. If you tune against test failures, declare that split validation and create a fresh untouched test suite in a new config/run.

The supplied full profile has 10 validation worlds and 100 final test worlds. Training scenarios use explicit seeds in [0,100000); validation starts at 100000 and test at 200000. Different seeds prevent direct scenario reuse but do not prove broad real-world coverage. Simulation currently varies start, target and pillars; it does not randomize vehicle mass, wind, latency or sensor errors.

## What counts as improvement
Best ranking is fewer crashed episodes first, then higher success rate, then higher mean return. This prevents a risky high-return policy from winning on reward alone. It can favor cautious timeouts: inspect success, timeout and collision metrics too. Success is reaching within 0.25m without a simultaneous crash. Crashes include contact, fence breach or excessive tilt. Collision density counts obstacle-contact episodes divided by total distance; it is not the same as crash rate. CI95 expresses sampling uncertainty. None of these measures prove real flight readiness.

## Field missions on the Pi (M5)
`Brain/config/pi5_field.json` is the Pi profile of the 10 × 10 m field mission (rollout 512, two threads, 60 s episodes). Missions take much longer to learn than single targets; prefer training them on the server and use the Pi for inference. See [FIELD_MISSIONS.md](FIELD_MISSIONS.md).
