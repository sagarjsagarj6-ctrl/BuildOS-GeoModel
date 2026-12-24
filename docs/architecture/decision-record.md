# UABI Phase 0 Decision Record

**Status**: Product-scope decisions and system contracts approved by the
project owner. Model-performance thresholds are pending the pilot benchmark
and block production-readiness claims.
**Date**: 2026-12-23
**Source**: `ideation.md`, `plan.md`, and project-owner answers in this session.

## Confirmed Decisions

| ID | Decision | Status |
|---|---|---|
| D-001 | This repository is UABI-only. UABI is an independent product; consumer applications integrate via public contracts, never internal imports or shared consumer databases. Keep the existing local folder/repository location for now; product identity and README are UABI. | Confirmed |
| D-002 | MVP: single-floor image/PDF → recognition and topology → human review → canonical model and editable 2D output. 3D and multi-floor capability follow in later phases. | Confirmed |
| D-003 | Provide a standalone React + TypeScript web review client that calls the Python API. It is not embedded in or coupled to consumer applications. | Confirmed |
| D-004 | Start container-first and provider-neutral. Do not select or bind production deployment to a cloud provider in this phase. | Confirmed |
| D-005 | Do not train on customer drawings or edits without explicit opt-in. Preserve source drawings and approved revisions while the project exists, support deletion, and make retention configurable. | Confirmed |
| D-006 | Publish a versioned REST API and prioritize a Python SDK. Add a TypeScript SDK after the API and review-client workflows stabilize. | Confirmed |

## System Boundary and Proposed Component Architecture

```text
External applications / UABI review web client
                    |
        Versioned REST API (Python)
                    |
      Async job coordinator / queue
                    |
  +-----------------+-------------------+
  |                 |                   |
Image intake   Perception/OCR   Topology and validation
  |                 |                   |
  +-------- Canonical model / revisions+
                    |
        Human review and approval
                    |
             Editable 2D output
         (3D is a later consumer)
```

- Keep the REST contract, canonical schema, model artifacts, and service packages owned by UABI.
- Persist source drawings and derived artifacts separately from metadata and job state. Select concrete storage and queue products during Phase 1 setup without changing public contracts.
- Model training and inference are separate environments. CPU development is supported; cloud GPU training is an optional deployment concern.
- Preprocessing is reversible and records coordinate transforms; it does not claim semantic interpretation.
- Perception returns observations with source coordinates, confidence/uncertainty, and model version. Deterministic geometry and graph algorithms validate relationships.
- Corrections are proposals, not mutations. A human approval creates a new canonical revision; 2D and future 3D generators consume that same approved revision.
- Use U-Net as the initial baseline because it is explicitly requested in the ideation. U-Net encoders, DeepLabV3+, SegFormer, instance segmentation, OCR, and other techniques remain experiment candidates, not assumed architecture decisions. Use graph algorithms and geometric constraints where deterministic methods suffice; use learned methods only where evaluation demonstrates value.
- No model family, accuracy, commercial dataset availability, or product readiness is represented as experimentally verified by this design.

## Initial Product and User Scope

- **MVP input**: single-floor PNG, JPEG, TIFF, or multipage PDF; enforce limits selected in implementation from threat and resource testing.
- **Primary workflow**: submit → asynchronous analysis → inspect observations and uncertainty → accept/reject/edit proposals → approve canonical revision → export editable 2D geometry.
- **3D and multi-floor**: out of the MVP; retain extensible floor and coordinate concepts in the schema without claiming these workflows are implemented.
- **User roles**: tenant-scoped administrator, editor/reviewer, and API service identity. Apply least privilege. Concrete identity provider and account provisioning are deployment decisions; use an OIDC-compatible integration boundary rather than a provider-specific user database.
- **Review conflict policy**: edits target an explicit revision. Reject stale writes with a conflict response; never silently overwrite an approved revision.

## Release Gates and Evidence Policy

### Hard invariants

These are zero-tolerance acceptance checks in automated tests and release review:

1. Zero silent mutations of original uploads or approved revisions.
2. Zero corrections promoted to approved/verified without an authorized human action.
3. Zero inferred geometry presented as a sourced measurement when calibration or units are unknown.
4. Every prediction/proposal has source provenance and confidence/uncertainty or an explicit reason those values are unavailable.
5. 2D output and future 3D output identify the same canonical source revision and element IDs.
6. Zero model-performance or production-readiness claims without reproducible evidence.

### Model and geometry performance thresholds

Do not invent IoU, precision/recall, boundary deviation, correction precision, latency, or 2D/3D alignment cutoffs before a representative, rights-cleared pilot set and baseline exist. Before any model or product release:

1. Freeze a representative, building/source-grouped evaluation set and metric definitions.
2. Measure the baseline and record sample coverage, per-class results, uncertainty calibration, false correction rate, geometry deviation, processing latency, and resource use.
3. Set per-stage numeric acceptance thresholds with the project owner from the measured baseline and intended risk; record them in a versioned benchmark decision.
4. Keep release **BLOCKED** until thresholds are approved and met on held-out data. Synthetic fixtures validate deterministic behavior only and do not establish model accuracy.

### Phase approval

At each phase boundary, provide test/evaluation results, limitations, and unresolved risks. The project owner makes the GO/BLOCKED decision. A BLOCKED decision prevents dependent phase work from being represented as complete.

## Implementation Constraints and Open Operational Choices

- API and model schemas are versioned; unknown values remain unknown rather than being silently defaulted.
- Upload handling must validate format and size, isolate parsing of untrusted files, authorize access per tenant, and avoid logging drawing contents.
- Protect stored files and credentials in transit and at rest using the deployment environment's supported controls. Keep secret values out of logs and source.
- Retention duration, deletion completion evidence, backup deletion semantics, exact upload limits, production identity provider, storage/queue product, cloud provider, and production SLOs remain deployment decisions. They must be recorded and tested before production use.
- Numerical model thresholds remain intentionally pending under the release-gate process above; this is not permission to claim success based on qualitative inspection.

## Phase 0 Exit

Product scope, repository boundary, review client, deployment posture, data-use policy, SDK priority, and system contracts are approved. The architecture and governance contracts are in `system-contracts.md` and `../data-governance/policy.md`. Phase 1 is unblocked. Model-performance release thresholds remain blocked until pilot data exists.
