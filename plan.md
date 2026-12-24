# Implementation Plan: Universal Architectural Blueprint Intelligence (UABI)

**Date**: 2026-12-23 | **Spec**: [ideation.md](./ideation.md)

## Summary

This plan turns the 12-phase UABI ideation into a dependency-aware delivery sequence. It preserves the independent-system, provenance, human-approval, and no-fabrication principles while moving shared contracts and the canonical model earlier, so topology, review, 2D, 3D, and APIs do not each invent incompatible representations.

The source document has no `REQ-XXX` identifiers. The IDs below are planning IDs derived from its stated requirements; proposed requirements added to close gaps are explicitly marked. The plan is for the complete product, not a claim that the currently almost-empty workspace already contains an implementation.

## Gap Review: Missing Decisions and Risks

These are specification gaps, not claims about defects in implemented code.

| ID | Gap / flaw in the ideation | Risk if unresolved | Plan response |
|---|---|---|---|
| G-01 | The canonical representation is introduced in Phase 8, although topology, corrections, review, and 2D/3D all depend on shared geometry and provenance (Phases 4–10). | Rework and incompatible representations across subsystems. | Define a versioned contract in Phase 0; implement its minimum viable form in Phase 1 and extend it in Phase 4. |
| G-02 | The API is specified in Phase 11, while async jobs, uploads, review, persistence, and integration boundaries affect earlier design. | Late discovery of incompatible service/data contracts and job lifecycle. | Decide API, job, persistence, and error contracts before implementation; deploy the service and SDK in later vertical slices. |
| G-03 | Acceptance criteria are mostly qualitative. Metrics are listed in Phase 12, but no baseline, threshold, confidence calibration target, or release gate is defined. | “Successful” results or production readiness cannot be objectively verified. | Establish benchmark protocol and per-stage thresholds in Phase 0; set numeric thresholds only after representative data and stakeholder decisions. |
| G-04 | No operational, privacy, security, or retention requirements are stated for user drawings and multipage PDFs. | Sensitive plans or malicious files may be mishandled; cost/reliability may be unacceptable. | Add proposed security/privacy requirements and a threat/data-lifecycle review before upload implementation; define deployment SLOs and recovery gates. |
| G-05 | Scale, calibration, coordinate-frame transformations, units, and conflicting dimensions are mentioned but not operationally defined. | Pixel geometry may be presented as metrically accurate; 2D/3D outputs may disagree. | Specify calibration and uncertainty semantics in the canonical contract; preserve “unknown” rather than infer unsupported measurements. |
| G-06 | Dataset licensing is required, but there is no policy for user-upload rights, consent, deletion, retention, or whether review edits can be reused for training. | Legal exposure and inappropriate training-data reuse. | Track source/license/consent and retention metadata; prohibit feedback reuse for training absent an explicit approved policy. |
| G-07 | Annotation taxonomy, adjudication, label quality, and leakage prevention are under-specified. | Unreliable training/evaluation and inflated metrics from related drawings in multiple splits. | Version taxonomy; add review/adjudication, quality checks, and building/source-level split rules. |
| G-08 | “Complete each phase independently” and wait for approval conflicts with cross-phase dependencies and no stated approver or gate evidence. | Teams may proceed with blocked dependencies or call partial work complete. | Define phase exit evidence, accountable approver, blocked behavior, and dependency gates in Phase 0. |
| G-09 | API lifecycle details and SDK targets are not specified (idempotency, cancellation, retries, expiry, pagination, callbacks, supported languages). | Fragile integrations and duplicate or orphaned jobs. | Resolve contract and SDK decisions before implementation; cover lifecycle and compatibility in API acceptance tests. |
| G-10 | The human-review product has no interaction platform, user/tenant model, concurrent-edit policy, or accessibility requirement. | Review state can be lost or users can overwrite each other; frontend scope is unbounded. | Select the initial review client and collaboration/accessibility scope in Phase 0; use revision-aware edits and audit history. |
| G-11 | No MVP, priority boundary, resource budget, hardware target, or throughput/latency objective is defined for the unusually broad product scope. | The work is not estimable and may remain perpetually “in progress.” | Define an MVP vertical slice, resource envelope, and staged capability acceptance before starting implementation. |
| G-12 | Repository identity conflicts: README says “BuildOS-GeoModel,” while ideation requires an independent UABI system and explicitly disallows dependence on BuildOS. | Product and repository boundaries may be misunderstood. | Resolve ownership/name and consumer boundary in Phase 0; keep external consumers behind documented contracts. |

### Planning blockers

No constitution, architecture analysis, API contract, data model, benchmark dataset, or project topology was present in the workspace at planning time. Therefore:

- This is a staged implementation roadmap, not a completed architecture design or proof that any model choice is optimal.
- Phase 0 must resolve the G-01 through G-12 decisions and produce approved architecture/data/API contracts before Phase 1 implementation begins. Model-specific numeric performance targets are set after a rights-cleared pilot benchmark exists, and remain a release blocker until then.
- Where a stack, threshold, or policy is unknown, the plan requires an explicit decision rather than silently selecting one.
- The repository is not yet a UABI implementation; the directory layout below is a proposed starting layout subject to Phase 0 approval.

## Technical Context

**Language/Version**: Python (version to be selected and pinned in Phase 0)

**Primary Dependencies**: FastAPI, Pydantic, OpenCV, NumPy, Pillow, PyTorch are named in the ideation; exact versions and alternatives require compatibility and license review.

**Storage**: Not specified. Select object storage, metadata/revision persistence, and job state approach during Phase 0.

**Testing**: Python unit, contract, integration, and end-to-end tests; exact runners and fixtures to be selected in Phase 0.

**Target Platform**: Independent service; CPU development and cloud GPU training are explicit goals. Cloud/provider and deployment target are undecided.

**Performance Goals**: Not specified. Establish latency, throughput, memory, GPU, and cost targets after representative workload measurement.
**Constraints**: Preserve source image and approved revisions; every inference/correction must retain source, confidence, and provenance; no fabricated geometry; human approval for uncertainty; commercial-use rights for data and checkpoints; 2D and 3D must use the same verified geometry.

### Proposed Requirements

The following requirements make implicit acceptance/security needs explicit. They are proposals for Phase 0 approval, not verbatim source requirements:

- **REQ-015**: Treat uploaded drawings as sensitive, untrusted input; define authorization, isolation, retention/deletion, and safe file-processing controls.
- **REQ-016**: Define measurable phase gates, benchmark protocol, quality thresholds, and production-readiness evidence before claiming accuracy or readiness.
- **REQ-017**: Define operational targets and failure/recovery behavior for job processing, storage, model deployment, monitoring, and resource/cost use.
- **REQ-018**: Define coordinate frames, units, calibration, and uncertainty so unmeasured geometry is never represented as verified metric geometry.
- **REQ-019**: Define job/API lifecycle and SDK compatibility requirements, including duplicate submission and recoverable failure behavior.
- **REQ-020**: Define review-client scope, revision conflict behavior, user/tenant boundaries, and accessibility expectations.
- **REQ-021**: Resolve the independent UABI repository/product identity and external-consumer boundary.

## Constitution Check

No `constitution.md` was found in the workspace. Gate is **provisional** and must be rechecked after Phase 0:

| Principle | Status | Evidence / condition |
|---|---|---|
| Independent product and repository; no BuildOS/MORQEN runtime dependency | Pass with blocker | Explicit in ideation; resolve repository identity conflict G-12 before implementation. |
| No fabricated geometry or silent topology changes | Pass | Retained as an invariant in every perception, correction, reconstruction, and approval gate. |
| Preserve source, provenance, confidence, and revision history | Pass | Included in canonical contract and correction/review tasks. |
| Commercially permitted datasets/checkpoints only | Pass | Dataset intake and model release require provenance and rights evidence. |
| Human approval for uncertain interpretation | Pass | Uncertainty and review status remain explicit; no automatic production retraining from unverified edits. |
| Reproducible, evidence-based evaluation | Pass with blocker | Evaluation is planned; numeric gates and benchmark protocol are Phase 0 blockers. |

## Applied Guidelines

- No matching technology-transformation guideline applies: this is a greenfield system plan, not a framework migration.
- Use the framework and library documentation for the selected versions during Phase 0; the names in the ideation are candidates, not a validated dependency lock.

## Implementation Steps

### Phase 0: Scope, Research, and Architecture Gate

#### Step 0.1: Confirm product scope and measurable release gates
- **Requirements**: REQ-001, REQ-014, REQ-016, REQ-017, REQ-020, REQ-021
- **Design inputs**: `ideation.md`; stakeholder decisions required for G-03, G-08, G-10, G-11, G-12.
- **Description**: Define MVP and non-goals, user roles/approver, representative drawing corpus, zero-tolerance invariants, the protocol for setting per-stage numeric thresholds, operating envelope, and phase exit evidence. Resolve whether the repo is UABI-only and how consumers integrate. Model-performance thresholds remain a release blocker until established against a rights-cleared pilot benchmark; do not claim readiness before then.

#### Step 0.2: Approve system boundaries and contracts
- **Requirements**: REQ-001, REQ-010, REQ-013, REQ-015, REQ-018, REQ-019, REQ-020, REQ-021
- **Design inputs**: Phase 1 architecture deliverables required by ideation; gap review G-01, G-02, G-04, G-05, G-09, G-10, G-12.
- **Description**: Produce the approved architecture, canonical schema, coordinate/calibration policy, upload and job lifecycle, persistence boundaries, security/data-lifecycle policy, review-client decision, and SDK/API compatibility policy. Compare candidate CV/geometry approaches against a benchmark plan; defer model selection until experiments support it.

#### Step 0.3: Define data and model governance
- **Requirements**: REQ-003, REQ-004, REQ-005, REQ-015, REQ-016
- **Design inputs**: Dataset rights and infrastructure deliverables in Phase 1; gap review G-03, G-06, G-07.
- **Description**: Approve dataset inclusion criteria, commercial rights evidence, user-upload consent/retention policy, annotation taxonomy and adjudication, building-level split strategy, model/checkpoint lineage, and feedback reuse rules.

### Phase 1: Independent Repository and Shared Foundations

#### Step 1.1: Establish repository, environments, and quality baseline
- **Requirements**: REQ-001, REQ-014, REQ-017, REQ-021
- **Design inputs**: Approved Phase 0 architecture and repository identity.
- **Description**: Create the independent Python project layout, pinned development/training/inference environments, CI checks, test harness, configuration, structured logging, and documented local CPU workflow. Keep training and inference dependency sets separate where justified by the approved design.

#### Step 1.2: Implement shared contracts and secure job foundation
- **Requirements**: REQ-001, REQ-002, REQ-010, REQ-013, REQ-015, REQ-017, REQ-018, REQ-019
- **Design inputs**: Approved canonical schema, API/job contract, threat/data-lifecycle decision, and storage choice.
- **Description**: Implement contract/version packages, validated upload boundary for approved image/PDF formats, source preservation, job state transitions, authorization hooks, retention metadata, and failure/error schemas. Add bounded input validation and safe handling for multipage PDF/image processing.

### Phase 2: Dataset and Annotation Infrastructure

#### Step 2.1: Build rights-aware ingestion and dataset registry
- **Requirements**: REQ-003, REQ-004, REQ-015, REQ-016
- **Design inputs**: Phase 0 rights, consent, retention, and dataset policy.
- **Description**: Implement ingestion for approved formats, source/license/permission records, provenance, dataset versions, and reproducible manifests. Reject or quarantine data whose commercial-use rights are unknown.

#### Step 2.2: Define annotations, review, and leakage-safe splits
- **Requirements**: REQ-004, REQ-005, REQ-006, REQ-016
- **Design inputs**: Approved taxonomy and benchmark/split strategy.
- **Description**: Implement versioned labels for architectural elements, masks/polygons, connectivity/adjacency, ambiguity, and annotation provenance; add validation and adjudication workflow. Split by building/source lineage so near-duplicate drawings cannot cross train/validation/test.

### Phase 3: Image Intake and Perception Baseline

#### Step 3.1: Implement deterministic image preparation
- **Requirements**: REQ-002, REQ-005, REQ-018
- **Design inputs**: Approved input limits, coordinate policy, and Phase 0 target workload.
- **Description**: Implement orientation, deskew, perspective and contrast operations as reversible preprocessing metadata. Preserve pixel-to-source transforms and report preprocessing failures; do not present enhancement as semantic understanding.

#### Step 3.2: Train and evaluate a genuine perception baseline
- **Requirements**: REQ-005, REQ-016
- **Design inputs**: Licensed, adjudicated dataset; approved benchmark and model lineage.
- **Description**: Establish the U-Net baseline and compare only justified alternatives on the agreed benchmark. Persist actual training/evaluation runs, checkpoint/data versions, class-level results, confidence calibration, and limitations; no placeholder metrics or unsupported model claims.

#### Step 3.3: Add recognition/OCR outputs with uncertainty
- **Requirements**: REQ-005, REQ-018
- **Design inputs**: Annotation taxonomy and canonical element/source-reference contracts.
- **Description**: Add only data-supported element classes and OCR for labels/dimensions. Emit source coordinates, confidence/uncertainty, model version, and explicit unknown/unsupported results; retain extracted text separately from verified measurements.

### Phase 4: Canonical Model and Topology

#### Step 4.1: Implement versioned canonical architectural model
- **Requirements**: REQ-010, REQ-018
- **Design inputs**: Phase 0 approved schema, coordinate frames, units, provenance, review states, and migration policy.
- **Description**: Implement schema validation and serialization for floors, geometry, elements, dimensions, IDs, coordinate transforms, confidence, source links, review state, and revision history. Keep unknown units/heights explicit and support schema compatibility tests.

#### Step 4.2: Extract graph, boundaries, and spatial relationships
- **Requirements**: REQ-006, REQ-010, REQ-018
- **Design inputs**: Perception output contract and canonical model.
- **Description**: Convert actual recognized elements into nodes, edges, faces, rooms, adjacency, connectivity, and access relationships. Detect invalid/self-intersecting polygons while preserving ambiguity and distinguishing openings from presumed wall failures.

### Phase 5: Topology Validation and Correction Suggestions

#### Step 5.1: Add explainable validation rules
- **Requirements**: REQ-006, REQ-007, REQ-016
- **Design inputs**: Canonical graph, geometry constraints, and benchmark failure cases.
- **Description**: Detect candidate gaps, duplicates, overlaps, inconsistent intersections, invalid boundaries, and contradictory relationships. Rules must identify evidence and possible false positives; never auto-close gaps or invent dimensions.

#### Step 5.2: Add provenance-preserving correction proposals
- **Requirements**: REQ-007, REQ-009, REQ-015
- **Design inputs**: Approved correction schema, review states, and rollback policy.
- **Description**: Store original and proposed geometry, reason, confidence, source coordinates, constraint results, and review requirement as separate revision data. Support accept/reject/modify/rollback operations without mutating the source drawing.

### Phase 6: Human Review and Revision Workflow

#### Step 6.1: Build the selected review client and review API
- **Requirements**: REQ-007, REQ-009, REQ-020
- **Design inputs**: Phase 0 UI, user/tenant, accessibility, and concurrency decisions.
- **Description**: Present source image, reconstruction, overlays, uncertainty, topology conflicts, and correction rationale. Support approved edit actions for walls, rooms, openings, labels, and dimensions; show uncertainty and missing data distinctly.

#### Step 6.2: Persist approvals, history, and feedback safely
- **Requirements**: REQ-009, REQ-010, REQ-015, REQ-020
- **Design inputs**: Revision, audit, retention, and feedback policies.
- **Description**: Implement undo/redo, optimistic revision conflict handling, audit history, immutable approved snapshots, and authorization checks. Keep user edits out of production training unless separately consented, reviewed, and versioned.

### Phase 7: Editable Vector and 2D Reconstruction

#### Step 7.1: Generate editable vectors from approved model geometry
- **Requirements**: REQ-008, REQ-010, REQ-011, REQ-018
- **Design inputs**: Approved model and export-format decisions.
- **Description**: Generate SVG or selected editable format plus structured geometry from the canonical model, with source-element links and explicit separation of observations, interpretations, proposals, and approvals. Do not use a raster trace as a substitute for editable architectural objects.

#### Step 7.2: Validate 2D geometry and coordinate fidelity
- **Requirements**: REQ-011, REQ-014, REQ-016, REQ-018
- **Design inputs**: Calibration policy, approved drawing fixtures, and geometry tolerances.
- **Description**: Add checks for wall thickness, room boundaries, openings, scale, unit conversion, multilayer/multifloor layouts, and export round trips. Compare output to verified canonical geometry using approved tolerances.

### Phase 8: 3D Geometry

#### Step 8.1: Reconstruct and validate 3D from the same verified model
- **Requirements**: REQ-010, REQ-012, REQ-014, REQ-016, REQ-018
- **Design inputs**: Canonical model, explicit unknown-height policy, and selected 3D export formats.
- **Description**: Generate walls/openings/floors and represented stairs/columns from verified 2D geometry; preserve element IDs and alignment. Keep absent heights/dimensions configurable or marked missing; validate mesh geometry and 2D/3D alignment without template geometry.

### Phase 9: Public API, Async Lifecycle, and SDK

#### Step 9.1: Publish versioned API and independent integration path
- **Requirements**: REQ-001, REQ-013, REQ-015, REQ-017, REQ-019, REQ-021
- **Design inputs**: Phase 0 API/job/security contracts and implemented subsystem interfaces.
- **Description**: Expose upload, analyze, job status/result, topology, corrections, approval, canonical model, 2D/3D reconstruction, model status, and health operations using the agreed versioned contracts. Implement authorization, idempotency, bounded retries, cancellation/expiry, rate limits, and documented errors as selected in Phase 0.

#### Step 9.2: Release SDK and test external-consumer independence
- **Requirements**: REQ-001, REQ-013, REQ-019, REQ-021
- **Design inputs**: Stable API contracts and SDK language decision.
- **Description**: Publish the selected SDK and API documentation; demonstrate the common workflow from a separate test consumer using only public contracts, with no internal Python imports or consumer-owned database assumptions.

### Phase 10: End-to-End Validation and Production Readiness

#### Step 10.1: Run representative end-to-end benchmark and failure tests
- **Requirements**: REQ-002, REQ-005, REQ-006, REQ-007, REQ-008, REQ-009, REQ-010, REQ-011, REQ-012, REQ-013, REQ-014, REQ-016, REQ-018, REQ-019
- **Design inputs**: Frozen test corpus, approved phase thresholds, and complete API/service stack.
- **Description**: Exercise clean, hand-drawn, broken, overlapping, skewed, low-resolution, irregular, ambiguous, missing-dimension, contradictory, and multifloor cases. Record stage metrics, uncertainty, false-correction rate, geometry deviation, 2D/3D alignment, latency, memory, and recovery evidence against approved gates.

#### Step 10.2: Harden deployment, monitoring, and recovery
- **Requirements**: REQ-001, REQ-013, REQ-015, REQ-017, REQ-021
- **Design inputs**: Selected cloud target, security policy, deployment topology, and operational objectives.
- **Description**: Package independent inference/training/model-registry deployment paths; add access-controlled secrets, monitoring, logs, model/checkpoint versioning, rollout/rollback, backup/recovery, and cost/resource dashboards as required by Phase 0.

#### Step 10.3: Produce readiness evidence and gated handoff
- **Requirements**: REQ-014, REQ-016, REQ-017
- **Design inputs**: All phase evidence and approved go/no-go policy.
- **Description**: Publish actual test/benchmark results, limitations, dataset/model rights evidence, unresolved risks, operational readiness, and a GO/BLOCKED recommendation. Do not declare production readiness if any mandatory gate is unmet.

## Project Structure

Proposed starting layout; finalize in Phase 0 and keep the repository independent of consumer applications.

```text
uabi/
  pyproject.toml
  apps/
    api/
    review/                 # only if a first-party review client is approved
  packages/
    contracts/
    canonical_model/
    image_io/
    perception/
    topology/
    correction/
    reconstruction_2d/
    reconstruction_3d/
    sdk/
  training/
    configs/
    experiments/
  datasets/                 # manifests/metadata only; licensed data excluded as policy requires
  models/                   # registry references/manifests; large artifacts managed separately
  tests/
    unit/
    contract/
    integration/
    end_to_end/
    fixtures/
  docs/
    architecture/
    api/
    data-governance/
    operations/
```

## Testing Strategy

- **appType**: Asynchronous API/service plus a human-review client if approved.
- **Critical user journeys**:
  1. Upload a permitted drawing, preserve its original, and receive a traceable analysis job result.
  2. Analyze a difficult drawing and expose uncertainty/topology findings without fabricating geometry.
  3. Review, edit, approve, reject, and roll back a correction while preserving revision provenance.
  4. Generate editable 2D and corresponding 3D outputs from the same approved canonical model.
  5. Integrate from a separate consumer through the public API/SDK and recover from job failure.
- **primaryValidationStack**: Unit/property tests for geometry and schemas; API contract tests; integration tests against selected storage/queue; end-to-end tests using the approved fixed drawing corpus; benchmark harness for model and geometry metrics.
- **fallbackMatrix**:
  - `infra-tier`: Production-equivalent storage/queue in integration tests → approved local substitutes. Document behavior not covered by each substitute.
  - `browser-tier`: Browser automation for the selected review client → service/API workflow tests when UI automation is unavailable; this does not prove visual usability.
- **Environment requirements**: CPU development must be supported. GPU is required only for training/evaluation workloads that need it. Container/runtime and browser requirements are Phase 0 decisions.
- **knownGaps**: Until licensed representative data exists, real-world generalization is unproven. Synthetic fixtures may test deterministic geometry but cannot validate model accuracy. Any infrastructure/browser fallback reduces coverage and must be reported.
- **Test data strategy**: Versioned, rights-cleared corpus with building/source-level split manifests; synthetic fixtures clearly labeled; no test or user data silently enters training sets.
- **Acceptance criteria**: Every phase meets its approved evidence gate. Numerical thresholds are intentionally not invented here; Phase 0 must set them using the benchmark corpus and stakeholder risk tolerance before implementation starts. Source preservation, provenance, no silent topology mutation, reviewability, and shared 2D/3D geometry are mandatory invariant checks.
- **Validation review expectations**: Independent review verifies actual dataset/model lineage, traceability, no-fabrication behavior, access/data-lifecycle controls, metric reproducibility, and that readiness claims do not exceed measured evidence.

## Complexity Tracking

No constitution violations are currently known. The separate training/inference environments, async job layer, canonical model, and review workflow are justified by explicit product requirements; simplify or split only after Phase 0 workload and ownership decisions.

## Task Breakdown

### Phase 0: Scope and Architecture Gate

- [x] T001 [Plan:0.1] Resolve MVP, non-goals, user/approver roles, zero-tolerance invariants, threshold-setting protocol, operating-envelope constraints, phase evidence, and repository identity in `docs/architecture/decision-record.md`.
- [x] T002 [Plan:0.2] Produce and approve system-boundary, API/job, persistence, canonical-model, coordinate-frame, review-client, and security/data-lifecycle contracts in `docs/architecture/`.
- [x] T003 [Plan:0.3] Record dataset/license/consent policy, annotation taxonomy, adjudication process, leakage-safe split policy, and model-feedback rules in `docs/data-governance/`.

### Phase 1: Independent Repository and Foundations

- [x] T004 [Plan:1.1] Create the independent Python repository layout, pinned dependency groups, CPU development setup, CI, and test harness in `pyproject.toml`, `.github/workflows/`, and `tests/`.
- [x] T005 [Plan:1.1] Add configuration, structured logging, and documented local setup in `packages/` and `docs/operations/development.md`.
- [x] T006 [Plan:1.2] Implement versioned API/job and canonical-envelope contracts in `packages/contracts/` and `packages/canonical_model/`.
- [x] T007 [Plan:1.2] Implement authorized upload validation, source preservation, job state transitions, retention metadata, and safe PDF/image intake in `apps/api/` and `packages/image_io/`.
- [x] T008 [Plan:1.2] Add contract and security tests for malformed/oversized inputs, job transitions, permissions, source immutability, and failure errors in `tests/contract/` and `tests/integration/`.

### Phase 2: Dataset and Annotation Infrastructure

- [x] T009 [Plan:2.1] Implement rights-aware dataset ingestion, manifests, provenance, and version metadata in `training/datasets/` and `docs/data-governance/`.
- [x] T010 [Plan:2.1] Add quarantine/rejection checks for missing rights, unsupported formats, and invalid manifests in `training/datasets/` and `tests/unit/`.
- [x] T011 [Plan:2.2] Define and validate versioned architectural annotation schemas, ambiguity labels, and source links in `packages/contracts/annotations/`.
- [x] T012 [Plan:2.2] Implement annotation review/adjudication and building/source-level dataset split validation in `training/datasets/` and `tests/integration/`.

### Phase 3: Image Intake and Perception

- [ ] T013 [Plan:3.1] Implement reversible deskew, perspective, orientation, denoise, and contrast preprocessing with coordinate transforms in `packages/image_io/`.
- [ ] T014 [Plan:3.1] Add tests proving transform provenance and source-coordinate round trips in `tests/unit/image_io/`.
- [ ] T015 [Plan:3.2] Implement the reproducible U-Net baseline training/evaluation pipeline and run tracking in `packages/perception/` and `training/`.
- [ ] T016 [Plan:3.2] Compare approved candidate models on the frozen benchmark and publish measured metrics/limitations in `docs/architecture/model-evaluation.md`.
- [ ] T017 [Plan:3.3] Implement OCR and data-supported architectural detections with confidence, uncertainty, model version, and source references in `packages/perception/`.
- [ ] T018 [Plan:3.3] Add unseen-drawing inference fixtures and output-contract tests in `tests/integration/perception/`.

### Phase 4: Canonical Model and Topology

- [ ] T019 [Plan:4.1] Implement canonical element IDs, floors, coordinate frames, units, provenance, review states, revisions, serialization, and schema validation in `packages/canonical_model/`.
- [ ] T020 [Plan:4.1] Add schema compatibility, migration, and unknown-dimension/unknown-height tests in `tests/contract/canonical_model/`.
- [ ] T021 [Plan:4.2] Implement graph extraction for endpoints, intersections, wall connectivity, openings, room faces, adjacency, and containment in `packages/topology/`.
- [ ] T022 [Plan:4.2] Add irregular-room, intentional-opening, disconnected-line, invalid-polygon, and provenance tests in `tests/unit/topology/`.

### Phase 5: Validation and Corrections

- [ ] T023 [Plan:5.1] Implement explainable geometric/topological validation rules with candidate evidence in `packages/topology/validation/`.
- [ ] T024 [Plan:5.1] Benchmark false positives and topology-detection performance against adjudicated cases in `tests/integration/topology/`.
- [ ] T025 [Plan:5.2] Implement immutable correction proposals and accept/reject/modify/rollback operations with full provenance in `packages/correction/`.
- [ ] T026 [Plan:5.2] Add tests that intentional openings and uncertain geometry are never silently closed or promoted to verified geometry in `tests/integration/correction/`.

### Phase 6: Human Review

- [ ] T027 [Plan:6.1] Build the approved review interface for source/reconstruction overlays, uncertainty, conflict explanations, and supported edits in `apps/review/`.
- [ ] T028 [Plan:6.1] Add accessibility, authorization, edit-validation, and revision-conflict tests for the selected review client in `tests/end_to_end/review/`.
- [ ] T029 [Plan:6.2] Persist undo/redo, immutable approval snapshots, audit history, and consent-governed feedback in `packages/canonical_model/` and `apps/api/`.

### Phase 7: Editable Vector and 2D Reconstruction

- [ ] T030 [Plan:7.1] Generate editable SVG/selected vector output and structured geometry from canonical approved elements in `packages/reconstruction_2d/`.
- [ ] T031 [Plan:7.1] Preserve source-element links and distinguish observations, interpretations, proposals, and approved edits in `packages/reconstruction_2d/`.
- [ ] T032 [Plan:7.2] Add scale, unit, wall/opening, polygon, export round-trip, and geometric-tolerance tests in `tests/integration/reconstruction_2d/`.

### Phase 8: 3D Geometry

- [ ] T033 [Plan:8.1] Generate walls, actual openings, floors, and represented stairs/columns from the canonical model in `packages/reconstruction_3d/`.
- [ ] T034 [Plan:8.1] Validate mesh integrity, missing-height behavior, canonical element links, and 2D/3D alignment in `tests/integration/reconstruction_3d/`.

### Phase 9: API, SDK, and Integration

- [ ] T035 [Plan:9.1] Expose versioned upload, analysis, jobs, topology, corrections, approval, canonical model, 2D/3D, model-status, and health operations in `apps/api/`.
- [ ] T036 [Plan:9.1] Implement the approved idempotency, cancellation, retry, expiry, authorization, rate-limit, and error contracts in `apps/api/` and `tests/contract/api/`.
- [ ] T037 [Plan:9.2] Publish the selected SDK and public API documentation in `packages/sdk/` and `docs/api/`.
- [ ] T038 [Plan:9.2] Build an external-consumer integration sample that uses only the public API/SDK in `examples/external-consumer/`.

### Phase 10: End-to-End Validation and Readiness

- [ ] T039 [Plan:10.1] Run the frozen representative corpus through all stages and record measured metrics, deviations, and limitations in `tests/end_to_end/` and `docs/validation/`.
- [ ] T040 [Plan:10.1] Exercise API failure/recovery, resource limits, and source/revision integrity; compare evidence to approved numeric gates in `tests/integration/`.
- [ ] T041 [Plan:10.2] Package inference/training deployment, model registry references, monitoring, rollback, access controls, and recovery documentation in `deploy/` and `docs/operations/`.
- [ ] T042 [Plan:10.3] Publish final GO/BLOCKED readiness report with evidence, rights, limitations, unresolved risks, and approver sign-off in `docs/validation/readiness.md`.

## Requirement Mapping

| REQ ID | Description | Plan Items | Implementation Evidence |
|---|---|---|---|
| REQ-001 | Independent, modular system for external consumers | 0.1, 0.2, 1.1, 1.2, 9.1, 9.2, 10.2 | `docs/architecture/`, `apps/api/`, `examples/external-consumer/` |
| REQ-002 | Process imperfect blueprint image/PDF inputs with traceable preprocessing | 1.2, 3.1 | `packages/image_io/`, `apps/api/` |
| REQ-003 | Use traceable datasets/checkpoints with verified commercial rights | 0.3, 2.1 | `training/datasets/`, `docs/data-governance/` |
| REQ-004 | Versioned annotation, human review, validation, and leakage-safe splits | 0.3, 2.2 | `packages/contracts/annotations/`, `training/datasets/` |
| REQ-005 | Recognize supported elements/OCR with confidence and model provenance | 2.2, 3.2, 3.3 | `packages/perception/`, `training/` |
| REQ-006 | Extract and reason over topology and spatial relationships | 2.2, 4.2, 5.1 | `packages/topology/` |
| REQ-007 | Explain and review corrections without silent geometry/topology changes | 5.1, 5.2, 6.1 | `packages/correction/`, `apps/review/` |
| REQ-008 | Reconstruct editable vectors traceable to source elements | 7.1 | `packages/reconstruction_2d/` |
| REQ-009 | Human approval, edit, undo/redo, provenance, and revision history | 5.2, 6.1, 6.2 | `apps/review/`, `packages/correction/`, `packages/canonical_model/` |
| REQ-010 | Versioned, technology-independent canonical model shared by outputs | 0.2, 1.2, 4.1, 4.2, 7.1, 8.1 | `packages/canonical_model/`, `packages/contracts/` |
| REQ-011 | Editable 2D geometry from approved canonical geometry | 7.1, 7.2 | `packages/reconstruction_2d/` |
| REQ-012 | 3D geometry from the same verified geometry with measurable alignment | 8.1 | `packages/reconstruction_3d/` |
| REQ-013 | Documented versioned API, async processing, and SDK | 0.2, 1.2, 9.1, 9.2 | `apps/api/`, `packages/sdk/`, `docs/api/` |
| REQ-014 | Automated tests and evidence-based phase/final acceptance | 0.1, 3.2, 7.2, 8.1, 10.1, 10.3 | `tests/`, `docs/validation/` |
| REQ-015* | Secure handling, access control, and lifecycle governance for sensitive/untrusted input | 0.2, 0.3, 1.2, 2.1, 5.2, 6.2, 9.1, 10.2 | `apps/api/`, `docs/data-governance/`, `docs/operations/` |
| REQ-016* | Numeric quality gates and reproducible benchmark evidence | 0.1, 0.3, 2.1, 2.2, 3.2, 5.1, 7.2, 8.1, 10.1, 10.3 | `training/`, `tests/`, `docs/validation/` |
| REQ-017* | Operational objectives, monitoring, failure/recovery, and resource bounds | 0.1, 1.1, 1.2, 9.1, 10.2, 10.3 | `apps/api/`, `deploy/`, `docs/operations/` |
| REQ-018* | Explicit units, coordinate calibration, and uncertainty semantics | 0.2, 3.1, 3.3, 4.1, 4.2, 7.1, 7.2, 8.1, 10.1 | `packages/canonical_model/`, `packages/image_io/`, reconstruction tests |
| REQ-019* | Reliable job/API lifecycle and SDK compatibility | 0.2, 1.2, 9.1, 9.2, 10.1 | `apps/api/`, `packages/contracts/`, `packages/sdk/` |
| REQ-020* | Defined review-client, access, concurrency, and accessibility behavior | 0.1, 0.2, 6.1, 6.2 | `apps/review/`, `tests/end_to_end/review/` |
| REQ-021* | Resolve repository identity and preserve independent consumer boundary | 0.1, 0.2, 1.1, 9.1, 9.2, 10.2 | `docs/architecture/decision-record.md`, `examples/external-consumer/` |

`*` Proposed gap-closing requirements to approve or revise in Phase 0.
