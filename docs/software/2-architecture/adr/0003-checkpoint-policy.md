# ADR 0003 — Immutable generations and held-out selection
Status: accepted for this delivery.

Persist complete model/optimizer/normalizer and RNG state, effective config, step/update counters, simulator seed state and source fingerprint. Use one atomically replaced catalog for latest and best. Stage on the same filesystem; allow one trainer per run using an OS lock. Retain the last five plus the top three evaluated generations by default. A run can retain more through configuration.

Rank validation candidates by fewer crashes, then more successes, then higher return. This is a conservative project selection rule, not a theorem that the model is safe. Strict ties keep the earlier candidate. Test seeds are never used by training selection. Resume restarts an episode; physics state and partially accumulated episode return are not restored. Therefore continuation is not bit-for-bit trajectory replay.

Checksums detect accidental corruption, not malicious tampering. Offline backups remain necessary; atomic rename is not a power-loss-proof storage system on every SD card.
