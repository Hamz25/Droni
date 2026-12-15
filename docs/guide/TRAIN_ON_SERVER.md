# Ubuntu server training → Raspberry Pi companion

Your confirmed setup is now: **Ubuntu Server, Ryzen 5 3500X, GTX 1660 Super, 10GB system RAM** for training; **Raspberry Pi 5, 4GB** for companion inference. The Ubuntu release, installed NVIDIA driver and Pi OS still need local checking. M4 is cumulative; you only need M4 for a fresh setup. Flight controller, sensors and airframe remain undecided.

## 1. Inspect the server
Run these on your Ubuntu server, not on the Pi:

```bash
cat /etc/os-release
uname -m
free -h
df -h
nvidia-smi
```

Expect x86_64 on the Ryzen server. nvidia-smi should identify the 1660 Super and driver. Its CUDA-version field describes driver capability, not the CUDA libraries installed in your Python environment. Droni keeps TensorFlow 2.16.2 pinned; do not blindly upgrade ML libraries while resuming a run. GPU memory and your 10GB system RAM are separate resources.

If nvidia-smi already works, keep the working driver initially and test TensorFlow. If the driver is absent or not working, use Ubuntu's hardware matching rather than guessing a driver version:

```bash
sudo apt update
sudo apt install ubuntu-drivers-common
sudo ubuntu-drivers list --gpgpu
sudo ubuntu-drivers install --gpgpu
```

Follow the package installation instructions and reboot when required, at a time that permits SSH interruption. Reconnect and verify nvidia-smi. Secure Boot may require completing key enrollment at the machine's console. Use the [Ubuntu NVIDIA guide](https://documentation.ubuntu.com/server/how-to/graphics/install-nvidia-drivers/) for driver/kernel mismatches. Do not mix unrelated driver installers.

## 2. Install a dedicated Python environment
Extract the M4 ZIP on the server and enter its Droni directory. Install host dependencies:

```bash
sudo apt update
sudo apt install -y git build-essential python3-venv python3-dev libgl1 libglib2.0-0 tmux unzip
```

Use Python 3.11 for the tested baseline. If python3.11 already exists:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

If your Ubuntu release supplies a different Python version, keep the system interpreter unchanged. One isolated option is uv installed through pipx:

```bash
sudo apt install -y pipx
pipx install uv
~/.local/bin/uv python install 3.11
~/.local/bin/uv venv --seed --python 3.11 .venv
source .venv/bin/activate
```

Use only one of these environment-creation methods. uv obtains standalone Python builds; see [uv installation](https://docs.astral.sh/uv/getting-started/installation/) and [Python management](https://docs.astral.sh/uv/guides/install-python/). Do not copy this x86 virtual environment to the ARM Pi.

For GPU-capable server training:

```bash
python -m pip install -r Brain/requirements-server-gpu.txt
bash scripts/install_simulator.sh
unset CUDA_VISIBLE_DEVICES
python Brain/src/compute.py --device gpu --threads 4
```

The GPU requirements install `tensorflow[and-cuda]==2.16.2` plus the baseline dependencies. This supplies the version-matched user-space NVIDIA libraries through pip; the host NVIDIA driver is separate. Do not also install arbitrary CUDA/cuDNN versions with apt for this recipe. TensorFlow's [installation guide](https://www.tensorflow.org/install/pip) documents the pip GPU path.

A successful compute probe reports selected=gpu, GPU name and a probe_device ending in GPU:0. It performs a synchronized matrix multiplication, not just device enumeration. The code selects the first visible GPU and enables memory growth. If no GPU is visible, it stops clearly instead of quietly training on the CPU. An inherited CUDA_VISIBLE_DEVICES=-1 hides GPUs; unset it on the server before GPU mode. If detection or the matrix operation fails, inspect the driver/library errors and resolve them before a long run.

CPU-only training is also supported:

```bash
python -m pip install -r Brain/requirements.txt
bash scripts/install_simulator.sh
python Brain/src/compute.py --device cpu --threads 4
```

The Pi-only PyBullet source-build procedure is not a required step on this x86 server. Use the matching PyBullet wheel when available. Start with one simulator process; do not allocate a pool of workers just because there are several CPU cores.

## 3. Smoke-test, then train
For the full local tests, install optional export dependencies too:

```bash
python -m pip install -r Brain/requirements-export.txt
python -m pytest -q
python Brain/src/train.py --config Brain/config/smoke.json --device gpu --steps 64 --out runs/server-smoke
python Brain/src/train.py --config Brain/config/smoke.json --device gpu --steps 96 --out runs/server-smoke --resume
```

This confirms the workflow on YOUR GPU. The delivered tests ran on a CPU-only host, so physical CUDA execution on a 1660 Super is not claimed. A smoke checkpoint is not a useful navigation policy.

Start a separate full experiment:

```bash
tmux new -s droni
source .venv/bin/activate
unset CUDA_VISIBLE_DEVICES
python Brain/src/train.py --config Brain/config/server.json --device gpu --steps 500000 --out runs/server-empty
```

Detach: Ctrl+B, then D. Reconnect: `tmux attach -t droni`. Stop gracefully with Ctrl+C. Resume the same run with the same config/source/device and a larger absolute budget:

```bash
python Brain/src/train.py --config Brain/config/server.json --device gpu --steps 1000000 --out runs/server-empty --resume
```

M4 defaults are server.json, runs/server and **CPU** unless --device gpu is explicit. GPU selection cannot be accidentally enabled just by installing a GPU wheel. compute.json records current device information; every generation embeds it. A device-mode change blocks same-run resume. Start a new run with --init-from for an explicit experiment change. Numerical behavior can vary between devices; portable weights do not imply bit-exact replay.

The server profile uses four TensorFlow CPU threads, rollout 1024, batch 128, four PPO epochs, and the same 64x64 actor as the Pi profile. The GPU does neural-network work; PyBullet physics remains CPU work. This small, sequential policy may be faster end-to-end on CPU because GPU calls have overhead. Compare fresh CPU and GPU runs using identical config and steps; include validation/save overhead and warm-up. Measure rather than assume a GPU speedup. Your 10GB RAM is a reasonable starting budget for one environment, but resource use must be measured locally.

Monitor from another terminal:

```bash
watch -n 2 nvidia-smi
tail -f runs/server-empty/metrics.csv
free -h
```

## 4. Train obstacle navigation and evaluate
Once empty-world behavior is useful, choose the actual best ID from runs/server-empty/catalog.json. Use that ID in place of BEST_GENERATION_ID below:

```bash
python Brain/src/train.py --config Brain/config/server_obstacles.json --device gpu --steps 500000 --out runs/server-pillars --init-from runs/server-empty/generations/BEST_GENERATION_ID
CUDA_VISIBLE_DEVICES=-1 python Brain/src/evaluate.py --run runs/server-pillars --checkpoint best --split test --report runs/server-pillars/final-test.json
```

Warm-start preserves learned model/normalizer weights but resets optimizer and counters. Same-run resume preserves optimizer/counters. CPU evaluation is deliberate here and useful before a CPU deployment. The final test report does not select checkpoints. Do not keep tuning against the final test seeds.

Latest five and best three generations are retained by default, with overlaps stored once. Models remain on the server for continuation. Read CHECKPOINTS.md for retention, backups and recovery.

## 4b. Field missions (M5)
Train the field task, ideally warm-started from the obstacle model above, then browse and fly the saves:

```bash
python Brain/src/train.py --config Brain/config/server_field.json --device gpu --steps 2000000 --out runs/field --init-from runs/server-pillars/generations/BEST_GENERATION_ID
python Brain/ui/server.py --runs runs
```

When the step budget is reached the trainer flies the latest generation, and the best one too when it differs, saving a replay of each; `--play-after latest|best|none` changes that. Reach the UI from your laptop through `ssh -L 8765:127.0.0.1:8765 USER@SERVER`. Details: [FIELD_MISSIONS.md](FIELD_MISSIONS.md) and [SAVES_UI.md](SAVES_UI.md).

## 5. Export on the server and package for the Pi
Stop training before export so retention cannot race file reads. The export can run on CPU even when training used the GPU:

```bash
CUDA_VISIBLE_DEVICES=-1 python Brain/src/export.py --run runs/server-pillars --checkpoint best --out exports/nav-v001
python scripts/package_companion.py --bundle exports/nav-v001 --out exports/nav-v001-pi.zip
```

Optional: append --onnx to the export command after installing requirements-export.txt. NumPy is the initial companion runtime; it needs no GPU. The exported bundle includes actor weights, normalization, schema, generation identity and numerical parity evidence. Training checkpoints stay on the server. GPU training does not make the exported weights GPU-only.

Transfer the newly built ZIP over your own SSH link; replace PI_USER and PI_HOST:

```bash
scp exports/nav-v001-pi.zip PI_USER@PI_HOST:~/
```

The companion ZIP contains only the model, five lightweight Python runtime modules, NumPy requirement, license, README and synthetic shadow records. It excludes TensorFlow training, optimizer, PyBullet and the full project documentation.

## 6. Run on the Pi companion
On a 64-bit Pi OS, with Python 3.11 available:

```bash
unzip nav-v001-pi.zip -d nav-v001
cd nav-v001/DroniCompanion
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python src/benchmark.py --bundle model
python src/shadow.py --bundle model --input examples/shadow.jsonl --output shadow.jsonl
```

Do not install training requirements or CUDA on the Pi for this runtime. Benchmark p95/p99 locally; the actor-only measurement excludes sensor/flight-link work. Shadow replay sends no commands. Actual flight still requires the sensor adapter, flight-controller adapter and supervisor in REAL_DRONE_DEPLOYMENT.md. The server need not remain connected during onboard inference. The Pi should communicate locally with the flight controller; flight decisions should not depend on a live training-server connection.

## Existing M3 runs
M4 changes source fingerprints and adds explicit compute mode to provenance, so do not overwrite M3 source inside an active resumable M3 run. Keep M3 to continue it unchanged, or warm-start a new M4 run from a retained compatible generation. Never edit run.json just to bypass the compatibility check. M4's packaged samples are newly generated CPU smoke artifacts, not GPU benchmarks or flight-trained models.
