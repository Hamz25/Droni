# Latest, best, generations and recovery

A run has run.json (immutable effective config and source fingerprint), environment.txt (installed packages), append-only metrics.csv and a catalog.json pointing to immutable generations/. Each generation contains agent.json, TensorFlow weights, Adam slots/iteration, model random generator, normalization.npz, numpy_rng.json, state.json and sha256.json. state.json records steps, completed episodes, generation, scenario RNG, losses and the validation result when evaluated.

- **latest**: newest committed update, even if not yet validated.
- **best**: highest ranked evaluated update in this run. Absent until first validation.
- **top generations**: the best three evaluated updates, plus the latest five by default. Overlap is stored once. Old best generations remain only if still top three or recent.
- **deployment export**: inference-only files created separately in M3. It has no optimizer and is not resumable training state.

All retention values are in the config. To keep all updates for an experiment, set keep_last to at least the planned number of generations before starting (ceil(steps/rollout)). Best retention is not archival backup. Estimate storage from actual generation size times the retention count; leave space for staging and a validation report. No disk-size promise is made before measuring your run.

The writer stages a new directory, flushes it, renames it and replaces the catalog atomically. latest and best change together. Interrupted staging does not change the catalog. A process killed between directory publication and catalog update may leave an unreferenced generation. Do not manually promote it. Move unreferenced directories to an investigation folder only after stopping training and validating them. A second trainer on the same run is rejected using a Linux advisory lock.

Checksums detect file corruption during resolve. They are not signatures. Keep artifacts private, validate their source and do not load untrusted TensorFlow/ONNX files. If current latest is corrupt, stop the trainer and recover a complete prior **run backup**; do not silently continue with partial files. To experiment from a retained intact generation, choose a new output directory and use --init-from. Full same-run resume always uses latest.

Resume restores optimizer, actor, critic, normalization and saved RNG states. It deliberately restarts an episode; physics state, current observation and partial episode return are not stored. It is not bit-exact replay of uninterrupted simulation, and different CPU/BLAS builds can change numerics. Counters represent committed training work. Logs are written after commit; in a crash, the catalog/state.json may be ahead of metrics.csv. Trust committed state, not the last CSV line.

Back up while training is stopped so pruning cannot race a backup. Example from the computer that stores your backups (replace user, host and actual directory):

```bash
rsync -a pi@PI_HOST:/home/pi/Droni/runs/pi5-empty/ backups/pi5-empty/
```

Verify the backed-up catalog and referenced files by running CheckpointStore.resolve in that environment. Keep both latest and known good exports when moving between machines. Changing source/config blocks resume intentionally; archive the ZIP, config and environment alongside each important run. Beta `.actor.weights.h5` prefixes are incompatible with the new action/schema format; retrain instead of pretending old checkpoints are resumable.

M4 adds compute_device to run provenance, compute.json at run level, and the compute probe metadata to each generation. Same-run continuation checks device mode as well as source/config. Use --init-from for an explicit new experiment with a different device mode. No physical GPU execution was tested in the supplied CPU evidence.
