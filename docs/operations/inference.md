# Inference operations status

The API now schedules an in-process background worker after durable job creation.
It loads immutable raster sources, verifies their digest, preprocesses, loads a
digest- and lineage-checked U-Net checkpoint, invokes OCR, maps segmentation and
OCR geometry to source pixels, and persists the versioned result. Missing model,
bad checkpoint, unsupported PDF/multipage input, and OCR failures become structured
failed jobs. A real checkpoint is not present, so current requests fail explicitly
with `model_unavailable`.

The worker currently supports one-page raster sources only. FastAPI background
tasks run in the API process; the existing repository has no external durable
queue, so process restarts can leave a job in `running`. Raw logits/class maps are
not persisted yet; the result contains postprocessed polygons and OCR observations.
These are operational limitations, not perception evidence.
