# Droni — M5
Autonomous navigation project by Hamza Ahmed (Spoon), Haider Ali, and Hussain Sarhan (V1P3R). Original authorship and license retained.

**M4 is cumulative: no M1, M2 or M3 installation is required.** Ubuntu Server (Ryzen 5 3500X, GTX 1660 Super, 10GB RAM) trains the policy. Raspberry Pi 5 (4GB) runs the exported actor as the companion computer. The flight controller, sensors and airframe are not selected yet.

Open Droni_Guide.html, chapter 4, or read [TRAIN_ON_SERVER.md](docs/guide/TRAIN_ON_SERVER.md) for installation, NVIDIA setup, training and Pi transfer. [Pi-only training](docs/guide/TRAIN_ON_PI.md) is an optional alternative.

After installing server dependencies:
```bash
python Brain/src/compute.py --device gpu
python Brain/src/train.py --config Brain/config/server.json --device gpu --steps 500000 --out runs/server-empty
python Brain/src/train.py --config Brain/config/server.json --device gpu --steps 1000000 --out runs/server-empty --resume
```

**M5 field missions:** an area (rectangle or polygon) with random waypoints, a saves UI and a sourced algorithms report.
```bash
python Brain/src/train.py --config Brain/config/server_field.json --device gpu --steps 2000000 --out runs/field
python Brain/src/play.py --run runs/field --checkpoint best          # add --gui on a desktop
python Brain/ui/server.py --runs runs                                 # then open http://127.0.0.1:8765
```
When training reaches its step budget it flies the latest generation (and the best one, if different) and saves replays. See [field missions](docs/guide/FIELD_MISSIONS.md), [saves UI](docs/guide/SAVES_UI.md) and [algorithms and why](docs/guide/ALGORITHMS.md) (also as Droni_Algorithms.pdf).

CPU mode uses --device cpu. GPU mode never silently falls back. Latest five and best three generations are retained by default. See [checkpoints](docs/guide/CHECKPOINTS.md) for full restoration and backup rules.

After training, held-out evaluation and model selection:
```bash
CUDA_VISIBLE_DEVICES=-1 python Brain/src/export.py --run runs/server-empty --out exports/nav-v001
python scripts/package_companion.py --bundle exports/nav-v001 --out exports/nav-v001-pi.zip
```

Transfer that generated companion ZIP to the Pi. Its README explains NumPy-only inference setup. The training server does not need to remain connected during inference. Actual sensor and flight-controller adapters still need implementation and testing.

[Status](docs/engineering/STATUS.md) · [UML](docs/engineering/ARCHITECTURE.md) · [Test report](docs/engineering/TEST_REPORT.md) · [Deployment](docs/guide/REAL_DRONE_DEPLOYMENT.md) · [Open decisions](docs/engineering/OPEN_DECISIONS.md)

Included samples are tiny CPU smoke tests, not flight-trained models. This release adds no arming or live flight commands. Never mix M4 source into a resumable M3 run; retain M3 or warm-start a new run explicitly.
