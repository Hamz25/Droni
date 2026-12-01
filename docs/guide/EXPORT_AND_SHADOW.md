# Export and shadow inference

Stop training before exporting or evaluating a run so retention cannot remove a selected generation while it is being read. Select a retained generation ID explicitly for reproducible promotion. The following defaults to best.

```bash
python Brain/src/export.py --run runs/pi5-pillars --out exports/nav-v001
```

This creates policy.npz, manifest.json and parity.json. The bundle contains only actor weights and frozen normalization, plus environment schema and provenance. Export compares 130 numerical probes against TensorFlow, with absolute/relative tolerance 2e-5. A mismatch fails export. This checks numerical equivalence, not navigation quality. `flight_qualified` is always false and cannot be made true by a command-line switch.

Optional ONNX path:
```bash
python -m pip install -r Brain/requirements-export.txt
python Brain/src/export.py --run runs/pi5-pillars --out exports/nav-v001-onnx --onnx
```
ONNX export writes explicit normalization, dense layers and tanh nodes (opset 13); ONNX Runtime CPU checks parity before publication. No tf2onnx conversion or unverified quantization is used. See [ONNX Runtime](https://onnxruntime.ai/docs/get-started/with-python.html).

Copy the complete version directory and runtime source to the future companion computer. Inference-only NumPy mode needs Python and numpy==1.26.4; it does not require TensorFlow, the critic, PyBullet or a training server. Keep an older verified bundle for rollback. Digests detect corruption, not authenticity. Use your trusted transfer channel and compare hashes. Version directories are immutable; export refuses to overwrite an existing destination.

```bash
python Brain/src/shadow.py --bundle samples/export_smoke --input examples/shadow.jsonl --output shadow-results.jsonl
python Brain/src/benchmark.py --bundle samples/export_smoke --iterations 2000
```

These sample commands work with the included tiny smoke export and **send nothing to a drone**. The first example record is fresh and the second stale, illustrating rejection. The replay input is already a calibrated observation snapshot, not raw MAVLink or camera data. The runtime adapter from actual sensors is still to be implemented.

Benchmark reports warm actor-only p50/p95/p99 latency. It excludes sensor acquisition, synchronization, safety checks, flight-link transport and the firmware controller. Record the full loop separately on the chosen companion computer; do not call an x86 actor benchmark a Pi result. A runtime release should include the selected checkpoint ID, separate held-out evaluation report, calibration/firmware versions, latency distribution and rollback procedure.

## M4 server-to-Pi transfer
After export on the Ubuntu server, run `python scripts/package_companion.py --bundle exports/nav-v001 --out exports/nav-v001-pi.zip`. Copy that ZIP to the Pi and follow its README. This packages the actor and NumPy runtime without training or simulation libraries. The full command sequence is in [TRAIN_ON_SERVER.md](TRAIN_ON_SERVER.md).
