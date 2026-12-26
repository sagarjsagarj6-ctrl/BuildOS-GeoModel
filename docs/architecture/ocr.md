# OCR integration, setup, and licensing review

The first adapter invokes a locally installed Tesseract executable with TSV
output. It keeps each word's raw returned string, confidence, and quadrilateral
bounding geometry. The adapter maps box corners through the preprocessing inverse
matrix into the original raster source-pixel frame. `OCRObservation` remains
distinct from `TextInterpretation`; parsed room names/dimensions are not produced
by OCR and any future interpretation begins unverified.

Tesseract's source is Apache-2.0, and the upstream `tessdata` and `tessdata_best`
repositories state Apache-2.0 for their data. The engine and trained-data files
are separate artifacts and must each be recorded with exact version/digest in a
deployment rights manifest. No executable or `.traineddata` is bundled here.
PaddleOCR's repository is also Apache-2.0, but its larger Paddle runtime and model
artifacts are not selected for this initial adapter. Tesseract has now passed
the authored synthetic floor-plan smoke test; no rights-cleared drawing corpus
evaluation has been run.

References: [Tesseract source license](https://github.com/tesseract-ocr/tesseract),
[Tesseract tessdata license](https://github.com/tesseract-ocr/tessdata),
[tessdata_best license](https://github.com/tesseract-ocr/tessdata_best), and
[PaddleOCR license](https://github.com/PaddlePaddle/PaddleOCR/blob/main/LICENSE).

## Development setup on Windows

This repository currently declares no Python OCR-engine dependency: the adapter
calls the native `tesseract.exe` CLI. The current Windows environment has an
installation at `C:\Program Files\Tesseract-OCR`, but its directory is not on
PATH. `winget.exe` is registered as App Installer 1.30.320.0 with package status
`Ok`; however, `winget --version`, `winget source list`, and package queries
return `0x8A150001` (`APPINSTALLER_CLI_ERROR_INTERNAL_ERROR`). The WinGet COM
diagnostic log shows its StoreEdgeFD request returning HTTP 200 before the
internal error, so the evidence points to a WinGet client/source initialization
problem rather than a Tesseract package lookup result. Do not infer package
absence or presence from that query.

For a fresh Windows setup, the Microsoft WinGet manifest pins package `5.5.3`
to this installer URL and publishes this installer SHA-256:

```powershell
https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe
BEE9E3434BD94FD65387D9BE28CD467A41F61B1275383B55B0F59A1331270AE4
```

Download and verify it before running the installer (machine scope may prompt
for administrator elevation):

```powershell
$installer = Join-Path $env:TEMP 'tesseract-5.5.3.20260724.exe'
Invoke-WebRequest `
  'https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe' `
  -OutFile $installer
$expected = 'BEE9E3434BD94FD65387D9BE28CD467A41F61B1275383B55B0F59A1331270AE4'
if ((Get-FileHash $installer -Algorithm SHA256).Hash -ne $expected) {
  throw 'Installer SHA-256 did not match the reviewed WinGet manifest.'
}
Start-Process -FilePath $installer -Wait -Verb RunAs
```

The manifest identifies package version 5.5.3 and installer build 5.5.3.20260724.
It is a reproducible installer source, not proof of the provenance of an
already-installed binary. The current installation has a matching registry
display version and publisher entry, but its original acquisition source is
unverified.

For a non-default installation, set `UABI_OCR_EXECUTABLE` to the absolute
executable path and `UABI_OCR_TESSDATA_DIR` to the directory containing
`eng.traineddata`. Verify the exact runtime from the same shell used to run the
tests:

```powershell
$env:PATH = 'C:\Program Files\Tesseract-OCR;' + $env:PATH
$env:TESSDATA_PREFIX = 'C:\Program Files\Tesseract-OCR\tessdata'
$exe = (Get-Command tesseract -ErrorAction Stop).Source
& $exe --version
& $exe --list-langs --tessdata-dir $env:TESSDATA_PREFIX
Get-FileHash $exe -Algorithm SHA256
Get-ChildItem $env:TESSDATA_PREFIX -Filter '*.traineddata' |
  Get-FileHash -Algorithm SHA256
```

If the installer puts `tessdata` elsewhere, use the directory printed by the
installation and set `UABI_OCR_TESSDATA_DIR` accordingly. The adapter executes
`--version` and `--list-langs` itself and hashes the exact executable and
language file on each fresh runtime inspection. Engine version and binary hash
are observed; language-data release/version remains `unverified` unless an
operator records the release and expected SHA-256. License fields also remain
`unverified` unless the installed artifact is tied to a reviewed rights record
and its expected digest. `--list-langs` alone does not prove a language file's
release or license.

To test the OCR adapter independently of the U-Net and API worker, run:

```powershell
uv run --group dev pytest tests/unit/test_ocr_adapter.py tests/unit/test_ocr_grouping.py
uv run --group dev pytest tests/integration/test_tesseract_real.py -v
```

The unit test suite mocks process responses and only checks error handling and
contracts. The integration test starts the actual executable against an
authored synthetic floor plan, checks labels, confidence and source-coordinate
boxes, and is skipped when the executable is absent. A synthetic smoke test is
not architectural-drawing accuracy evidence. Do not merge its output into a
benchmark or report it as accuracy.

The current test uses PSM 6 for its separated room labels; adapter default PSM
11 missed those labels in a real run. This setting is limited to the synthetic
test and does not change the adapter default. For an auditable real run, capture
the JSON evidence file:

```powershell
$env:PATH = 'C:\Program Files\Tesseract-OCR;' + $env:PATH
$env:TESSDATA_PREFIX = 'C:\Program Files\Tesseract-OCR\tessdata'
$env:UABI_OCR_EVIDENCE_PATH = 'docs/validation/tesseract-real-smoke.json'
uv run --group dev pytest -p no:cacheprovider -p no:tmpdir -v `
  tests/integration/test_tesseract_real.py
```

The current verified engine/data inventory is saved in
`docs/validation/tesseract-runtime-inventory.json`; the actual word observations
and source-coordinate polygons are in `docs/validation/tesseract-real-smoke.json`.

## Reproducible drawing evaluation

`training/perception/ocr_evaluation.py` accepts manually reviewed text boxes
whose item IDs are verified against a frozen Phase 2 registry manifest and
`test` split. Ground truth JSON must record dataset/version, split version,
ground-truth version, reviewer, item/page, `room_name`/`dimension`/`other_text`,
text, source-frame `[left, top, right, bottom]`, and
`manually_verified: true`. The registry verifies source digests and rights
before the harness runs. Synthetic items are ineligible for the registry's
evaluation split. Run it with a Python entry point that calls
`evaluate_ocr(DatasetRegistry(...), Path(...))`; save its returned JSON without
editing reported metrics.

The harness records dataset and split digests, source lineage, preprocessing
version, actual engine version/hash, language-data digest, character and word
error rates, room/dimension exact matches, box precision/recall at the declared
IoU threshold, caller CPU time, wall time, and process RSS when `psutil` is
present. Caller CPU excludes Tesseract's child process. RSS is a post-page
caller-process sample and does not measure the child's peak. Report those
limits with results; process-tree monitoring is still required for true engine
CPU and peak-memory figures. Report RSS as unavailable if `psutil` is not
installed. Keep the test split frozen, manually review every reference box and
text, and publish the source lineage with the result. No approved architectural
OCR evaluation corpus or ground-truth file is currently present in this
repository.

Unit tests mock TSV responses and test coordinate mapping separately. They do
not demonstrate real OCR. OCR remains unaccepted until the real executable test
passes and a reviewed drawing evaluation is run.
