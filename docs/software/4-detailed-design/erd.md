# Artifact data model

No relational database is needed for this baseline. A Run owns an immutable config, package versions, appended metrics and a Catalog. Catalog has one latest and optional best Generation reference. Each retained Generation owns a complete checkpoint, training State, zero or one ValidationResult, and file hashes. ExportBundle references one Generation and owns actor/normalization files, a Manifest and a ParityReport. A final TestReport references a Generation but never changes Catalog.best.

Referential invariant: catalog pointers must reference committed retained directories. Pruning occurs only after catalog replacement and protects recent/top generations. Detailed layout and crash recovery: [CHECKPOINTS.md](../../guide/CHECKPOINTS.md).
