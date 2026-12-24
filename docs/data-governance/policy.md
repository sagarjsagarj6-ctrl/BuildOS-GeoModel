# UABI Data and Model Governance (Phase 0)

**Status**: Initial policy approved for system design. Production retention
durations, jurisdictional requirements, and dataset-specific permissions must
be validated before deployment or ingestion.

## Customer Drawing Policy

- Customer drawings and review edits are operational data, not training data.
- Training use is disabled unless the customer gives explicit, recorded opt-in under terms that identify intended use and retention. Opt-in does not override third-party rights or applicable law.
- Preserve the original source and approved revisions while the associated project exists. Provide authorized deletion and configurable retention. Define deletion of derived artifacts, indexes, backups, and queued copies before production launch.
- Tenant-isolate access to originals, previews, model outputs, annotations, and revisions. Avoid drawing content in application logs and telemetry.
- Do not copy customer submissions into public or shared evaluation datasets without separate rights and consent review.

## Dataset Intake and Rights Evidence

No specific third-party dataset has been approved or represented as cleared yet. Accept a dataset item for training/evaluation only when its registry entry records:

- Original source, source URL or acquisition record, acquisition date, and accountable reviewer.
- Exact license/terms version and evidence that commercial use, modification, redistribution (if applicable), and model-training use are permitted.
- Attribution, share-alike, derivative-work, privacy, and other restrictions.
- Consent or rights basis for identifiable or customer-provided content, where applicable.
- Dataset version, file digest, intended split/use, and removal history.

Unknown or ambiguous rights are a blocking condition: quarantine the item and exclude it from training, evaluation, and released checkpoints until resolved. Academic/research availability alone is not evidence of commercial permission. Recheck rights when terms or intended uses change.

## Phase 2 Registry and Intake Behavior

The local implementation is `training.datasets.DatasetRegistry`. It copies
accepted sources into immutable dataset-version directories and records a
content digest, detected media type, page dimensions, source/license evidence,
intended uses, building/source lineage, and the accountable curator. Dataset
and split manifests use canonical JSON digests; timestamps are retained as
provenance but are not part of the content digest. Every version after the
first must name its parent; every source item absent or changed from that
parent must have an explicit removal record with the previous digest, reason,
reviewer, and date. Historical version blobs are not automatically purged by
this registry; authorized deletion and license-withdrawal handling remain
required before production use.

Registry callers must configure positive file-size, page-count, pixel-count,
and inspection-time limits. Intake accepts only the supported PNG, JPEG, TIFF,
and PDF signatures and validates the copied file with the bounded image
inspector. Unknown rights, missing customer opt-in, unsupported/corrupt files,
and invalid manifests are rejected; failed staged copies are removed and are
not made available to training or evaluation. The registry records and
validates supplied rights evidence but does not independently determine the
legal meaning or continuing validity of license terms; the named rights
reviewer remains accountable for that decision. Rights records include explicit
commercial, modification, training, evaluation, and redistribution permissions,
plus attribution requirements and share-alike, derivative-work, privacy, and
other restrictions for reviewer assessment.

Synthetic items are restricted to parser/geometry tests and must be excluded
from model splits. A training, validation, or test assignment must be
authorized by the item's intended-use and rights records. Split manifests must
assign every item exactly once and keep all records connected by either
building ID or source lineage in the same split. Frozen split manifests
identify the exact dataset-manifest digest. These controls cannot discover
undisclosed near-duplicates when their building or source-lineage metadata is
incomplete or inaccurate.

## Annotation Taxonomy (Initial Version 0.1)

Use explicit, source-grounded labels; permit `unknown`, `ambiguous`, `occluded`, and `not_applicable`. Do not fill missing information merely to make annotations complete.

| Label family | Initial labels / required annotation |
|---|---|
| Walls | Wall region/centerline where observable; disconnected segments remain separate; mark uncertain extent |
| Openings | Door, window, other opening, or unknown opening; record visible bounds and confidence |
| Spaces | Room/space region, polygon where boundary is supported, room label text as separate OCR observation |
| Structure | Column and stair when supported by the drawing; unknown when symbol meaning is unclear |
| Geometry | Lines, endpoints, corners/intersections, polygons, source page and source-coordinate geometry |
| Relationships | Wall connectivity, room adjacency, containment, and access only when supported; evidence/source references required |
| Dimensions/text | Raw recognized text, text geometry, parsed value/unit as a separate interpretation, verification status |
| Quality/ambiguity | Broken/overlapping/skewed/faded marks, boundary uncertainty, annotation confidence and adjudication status |

Taxonomy changes are versioned. Every annotation links back to a source page/region and records annotator/reviewer provenance.

The first executable schema is taxonomy `0.1.0` in
`packages/contracts/src/uabi_contracts/annotations/`. Annotations require
source IDs, source digests, page indices, page-local coordinate frames,
taxonomy-compatible labels, and valid relationships. Raster coordinates use
the source-pixel, top-left frame; PDF coordinates use normalized page-local
points in a top-left frame after page rotation. Annotation geometry is checked
against inspected page bounds, polygons must have non-zero area and may not
self-intersect, and ambiguous labels require an explanation. Raw dimension/text
observations remain separate from parsed dimension values, units, and explicit
verification state. The annotation store retains every revision snapshot and
revisioned draft, review, adjudication, dispute, and requested-change events;
stale edits are rejected by expected revision.

## Annotation Quality and Dataset Splitting

- Validate geometry bounds, polygon validity where applicable, required source links, label vocabulary, and cross-reference integrity automatically.
- Route ambiguous or disputed labels to human adjudication; preserve disagreement/uncertainty rather than forcing consensus.
- Split by building and source lineage, not by individual cropped image. Near-duplicate pages, revisions, and crops from one building must remain in a single split.
- Freeze split manifests and dataset digests for every reported experiment. Changes to labels or membership create a new dataset version and invalidate unqualified comparisons.
- Synthetic data may validate parsers and deterministic geometry; report it separately and never treat it as evidence of real-world model performance.

## Model and Checkpoint Lineage

Every checkpoint release must identify the training code/config, dependency versions, dataset and split manifests, rights evidence, evaluation report, checkpoint digest, and known limitations. Block a checkpoint if any training data has unresolved rights or if a required metric/acceptance gate is missing.

Human corrections are stored as feedback but are not automatically used to retrain production models. Reuse requires explicit opt-in, rights review, privacy review, quality review/adjudication, and assignment to a new versioned dataset.

## Governance Gates

1. No dataset item with unresolved rights enters a train/evaluation split.
2. No customer data enters training without recorded opt-in and separate rights review.
3. No benchmark result is published without frozen dataset/split and checkpoint lineage.
4. No production model is promoted without approved numeric thresholds and passing held-out evaluation.
5. Any deletion/retention exception is recorded, justified, and communicated to the data owner.
