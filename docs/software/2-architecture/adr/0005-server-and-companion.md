# ADR 0005 — Ubuntu training server, Pi companion
Status: accepted from user hardware clarification.

Training moves to Ubuntu Server with Ryzen 5 3500X, GTX 1660 Super and 10GB RAM. Pi 5/4GB becomes the companion. Keep the 64x64 actor and observation contract so server compute changes do not enlarge onboard inference. Retain headless single-environment simulation until throughput is measured.

Add explicit cpu/gpu modes; gpu must pass a device operation probe. Limit visible GPU selection to the first visible device and enable memory growth. CPU remains the CLI default. Record compute information in run artifacts and require the same mode for same-run continuation. Keep a CPU baseline because sequential simulator and small-network overhead may dominate GPU gains.

Export normalization and actor weights on the server. Package only lightweight runtime/model files for the Pi. No training framework, simulator or virtual environment is transferred. Real CUDA execution and Pi timings are pending hardware-specific checks; this change does not add a flight-controller adapter.
