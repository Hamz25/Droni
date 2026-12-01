# Change log

## M4
Moved the primary training workflow to Ubuntu Server; added explicit CPU/GPU selection and synchronized GPU probe, compute provenance, conservative server profiles, NumPy-only companion package builder, updated guide/UML and regression checks. Pi 5 is now the companion computer.

## M3
Added inference-only NumPy actor, optional ONNX graph export and parity checks, strict snapshot contract, ENU/NED velocity conversion, conservative offline safety checks, JSONL shadow replay, actor benchmark, CI recipe, deployment/rollback guide and standalone interactive HTML. Corrected placeholder documentation and annotated future mission scope.

## M2
Added Pi 5 CPU config, transactional retained generations, full optimizer/RNG/normalizer restoration, held-out validation/test splits, checksums, one-writer lock, exact step counts, append logging and graceful stop. Corrected PID reset, crash precedence and ray-distance interpretation. Changed executed actions to tanh-bounded latents (new schema; beta weights incompatible).

## M1
Reviewed supplied source/docs, preserved original authorship, established requirements, UML, ADRs and honest implementation boundaries.
