# Phase 3 validation report (in progress)

## Implemented

- Reversible raster preparation with conditional EXIF orientation, deskew,
  explicit-quadrilateral perspective correction, conditional denoising/contrast,
  optional adaptive threshold, bounded downscaling, and explicit crop composition.
- Source-coordinate mapping in both directions and quality diagnostics.
- Versioned perception result/element contracts with source provenance and OCR raw
  text requirements.
- Configurable U-Net architecture source and explicit taxonomy class mapping.
- Dataset loader tied to Phase 2 frozen manifests and adjudicated annotations;
  reproducible train/validation loop and lineage-checked checkpoint serialization.
- Tesseract TSV adapter preserving raw observations and source-frame boxes, with
  room/dimension interpretations represented separately and left unverified.
- API background worker path with explicit unavailable-model, invalid-checkpoint,
  unsupported-source, and OCR failure states.

## Evidence and blockers

- Tests cover deterministic synthetic transform fixtures and output contracts,
  mask adaptation, mocked OCR adapter behavior, checkpoint serialization, and
  model-unavailable API behavior. The three tests requiring PyTorch were skipped.
- `python -m compileall -q packages training tests` and `git diff --check` passed.
  Full repository Ruff checks passed. Full pytest passed **49 tests**, with **3
  PyTorch-dependent tests skipped** because PyTorch is absent. Tests ran under the
  available system Python 3.12 package set using a temporary workspace path shim;
  the standard uv environment was not available. pytest emitted pre-existing
  dependency deprecation warnings and a Pydantic `model_training` namespace warning.
- `uv lock` could not complete because the environment refused PyPI connections
  while resolving workspace dependencies. `uv.lock` is therefore still stale and
  `uv sync --locked` is not verified.
- Dataset readiness: **BLOCKED**. No approved annotated rights-cleared corpus or
  frozen train/validation/test manifests are present.
- Training execution/checkpoint: **BLOCKED**. No real model has been trained and
  no lineage-backed checkpoint exists.
- OCR and supported recognition inference: **BLOCKED**. No OCR engine, deployed
  executable, or deployed checkpoint exists. The OCR adapter is implemented but
  untested against a real engine; no recognition classes are operational.
- Unseen-drawing evaluation, metrics, and resource measurements: **BLOCKED**.
- Segmentation encoder licensing: no pretrained encoder/checkpoint is integrated;
  no candidate rights review has been completed. OCR engine and data licensing
  review is documented separately in `docs/architecture/ocr.md`.

## Completion percentage

**33% (2 of 6 Phase 3 plan items)**, counting each unchecked T013–T018 item
equally and counting an item only when its acceptance is demonstrated. T013
preprocessing and T014 transform tests are implemented and passed. T015 training
infrastructure is implemented but cannot be executed without PyTorch and a
governed corpus; T016 evaluation, T017 operational OCR, and T018 genuine
unseen-drawing inference remain blocked. The worker/API failure path is covered,
but that does not satisfy T018's unseen-drawing criterion.

This report records implementation status only. It does not claim genuine
architectural recognition, model accuracy, or Phase 3 completion.

## OCR milestone update (2026-12-26)

- `TesseractOCR` probes `--version` and `--list-langs`, hashes the resolved
  executable and requested `.traineddata`, and records verified-state fields.
  Room-name and dimension candidates stay separate from raw words and remain
  `unverified`.
- A real installation was found at `C:\Program Files\Tesseract-OCR`. It was
  not installed during this turn. The executable reported version
  `5.5.3.20260724`, and its SHA-256 is
  `c66f0f12ed76f6aa455dac97684bbc86756d6a732380bee09122454cfda3f420`.
  Available languages were `eng` and `osd`. Trained-data SHA-256 values are in
  `docs/validation/tesseract-runtime-inventory.json`. Exact data release,
  acquisition provenance, and installed-distribution licenses remain
  unverified. The Windows registry contains a matching display version and
  publisher, but this does not prove installer source.
- The earlier WinGet query was not evidence that Tesseract was absent. WinGet
  1.30.320.0 is registered and reports package status `Ok`, but `--version`,
  `source list`, and package queries return `0x8A150001`,
  `APPINSTALLER_CLI_ERROR_INTERNAL_ERROR`. Its diagnostic log shows a StoreEdgeFD
  HTTP 200 before the internal error; the specific client/source initialization
  defect was not identified.
- The real-engine integration test **passed** using that executable and English
  data with test-only PSM 6. Actual raw observations were `BEDROOM` (0.96691109),
  `KITCHEN` (0.96440704), `12` (0.95407883), and `ft` (0.95407883). Source-frame
  polygons, source digest, runtime hashes, and test metadata are saved in
  `docs/validation/tesseract-real-smoke.json`. The test checks source-coordinate
  round trips through the preprocessing transforms and confidence bounds. PSM
  11 missed the room labels on this fixture; the test-specific setting does not
  change the adapter default.
- OCR-focused tests: **8 passed**, including real-engine execution and mocked
  missing executable, missing language data, timeout, and malformed TSV paths.
  The full repository suite with Tesseract on PATH passed **55 tests** with
  **3 skips**, all PyTorch-dependent. Ruff, formatting, Python 3.12 compilation,
  and `git diff --check` passed. Both pytest runs emitted three pre-existing
  dependency/Pydantic warnings.
- The synthetic smoke test establishes real execution, not recognition accuracy
  on architectural drawings. No approved manually reviewed architectural OCR
  evaluation corpus is present, no drawing metrics were generated, and
  child-process CPU/peak-memory evaluation remains incomplete. The API worker
  remains checkpoint-gated; standalone OCR did not require or use a U-Net.
- **T017 remains unchecked.** Real-engine smoke acceptance is now demonstrated,
  but full T017 acceptance for data-supported architectural recognition has not
  been demonstrated on reviewed drawings. Phase 3 remains at **33%** under the
  existing six-item calculation.
