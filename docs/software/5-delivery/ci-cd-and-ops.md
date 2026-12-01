# CI and operations
Use scripts/install_simulator.sh and `python -m pytest -q` in a clean Python 3.11 environment. CI tests CPU behavior and smoke training, not Pi timings or flight hardware. Keep large training outputs out of Git; archive important runs separately. The .github/workflows/test.yml workflow in M3 captures these checks.

Source and config fingerprints protect continuation. Upgrade dependencies in a new branch/run, repeat restore/export tests and compare held-out behavior. Never automatically deploy a new best checkpoint to a vehicle. Training CI and flight release are separate decisions.
