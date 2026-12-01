# API and artifact contracts

The CLI is the current public interface; there is no HTTP API. Training accepts a validated JSON config, absolute total --steps, output run and optional --resume or --init-from. evaluate.py selects a retained generation and seed split and writes a new report. export.py writes a new inference bundle. shadow.py reads JSONL and writes decisions without sending commands.

[Observation/action contract](../../guide/OBSERVATION_CONTRACT.md) defines vector indices, units, frames and freshness. [Checkpoint contract](../../guide/CHECKPOINTS.md) defines committed artifacts and recovery. Invalid input fails explicitly; no implicit beta checkpoint migration or arbitrary sensor substitution is supported.
