# ADR 0004 — Portable export before flight integration
Status: accepted for this delivery; flight-stack selection deferred.

Export the deterministic actor and frozen observation normalization to a versioned NumPy bundle; optionally export the same graph to ONNX. Do not copy an optimizer checkpoint directly into a flight loop. NumPy offers a lightweight inspection/runtime path; ONNX addresses the original roadmap with a separate dependency and parity check.

Implement replay/shadow inference and a pure safety gate. No real sensor or MAVLink adapter exists in this release because the flight controller, sensors and companion computer are unknown. PX4 is used as a documented example, not a finalized purchase decision. ArduPilot needs its own Guided-mode adapter and tests.

Before physical autonomy: calibrate frames and sensors, model the selected airframe, measure latency, pass SITL and bench fault tests, verify RC override and firmware failsafes, then supervised bounded flight tests. A simulator checkpoint alone cannot close those gates.
