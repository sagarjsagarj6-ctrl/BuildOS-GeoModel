# Training operations status

Training components require the optional `training` dependency group. The loader
verifies the Phase 2 manifest and frozen split, revalidates annotation source
references, and uses adjudicated raster pages only. The trainer uses deterministic
seeds, safe paired flips, letterbox resize, cross-entropy plus Dice loss, validation
metrics, atomic checkpoint writes, and a lineage-bound JSON/JSONL run record. The
test loader is separate and can be evaluated only through the explicit held-out
evaluation function; training never consumes it.

No valid corpus or split currently exists in the repository. The pipeline has not
been run end to end. Do not train on fixtures or operational/customer uploads,
and do not publish model performance. The current environment also lacks PyTorch;
the architecture and checkpoint serialization tests are present but skipped until
that dependency is available.
