# UABI System Contracts (Phase 0)

**Status**: Approved for implementation; public schemas must be versioned and
contract-tested before release.

The Phase 1 local foundation uses SQLite for job/metadata durability and the
local filesystem for immutable source blobs. It records queued jobs but does
not yet run an analysis worker. Production storage, queue, and worker adapters
must preserve these contracts.

## Service Responsibilities

| Component | Owns | Must not |
|---|---|---|
| API service | Authentication boundary, upload validation, versioned REST contracts, job creation/status, review commands | Import consumer application modules or use consumer databases |
| Job coordinator | Durable state transitions, retries under explicit policy, cancellation and terminal errors | Return success-shaped results for failed analysis |
| Image intake | File decoding, page extraction, source metadata, reversible preprocessing transforms | Replace or overwrite the original drawing |
| Perception | Candidate masks/objects/text, model/checkpoint lineage, confidence and uncertainty | Claim topology or metric correctness from visual plausibility |
| Topology/validation | Graph, boundaries, adjacency, geometry checks, issue evidence | Treat every open boundary or gap as an error |
| Correction service | Immutable proposed changes and review state | Apply proposals silently |
| Canonical model | Versioned authoritative verified representation and revision history | Conflate observations, proposals, and human-approved geometry |
| Review client | Present source, overlays, uncertainty, issues, and revision-aware edits | Mark model output verified without explicit reviewer action |
| Reconstruction | Editable output derived from a specified canonical revision | Reinterpret the source raster independently or use template geometry |

## Asynchronous Job Contract

1. `POST /v1/blueprints` accepts one supported image/PDF upload and returns a blueprint resource ID. In the single-floor MVP, pages are processed independently; no cross-page or cross-floor relationships are inferred. Upload limits, supported MIME signatures, and page limits are configured and tested before deployment.
2. `POST /v1/blueprints/{id}/analyze` starts an asynchronous analysis and returns `202 Accepted` with a job ID. Require an idempotency key for retriable submission; repeating a key with the same request returns the same job, while a conflicting request with that key is rejected.
3. Job states: `queued → running → succeeded | failed | cancelled`. Terminal states never transition back to running. Retries are bounded and recorded as attempts; callers can distinguish retryable failures from terminal failures.
4. `GET /v1/jobs/{job_id}` returns state, timestamps, attempt count, and a structured error on failure. `GET /v1/jobs/{job_id}/results` returns results only for a successful job; queued/running returns `409`, failure returns the documented problem response, and cancelled returns `410`.
5. Cancellation is best-effort while queued/running and idempotent. Expiration and retention of job metadata/artifacts follow configured policy; deletion removes or schedules removal of associated source and derived artifacts and emits auditable status. Phase 1 records source retention policy/expiry but does not implement automatic expiration or a deletion endpoint.
6. Every resource operation checks tenant authorization. Do not reveal whether another tenant's resource exists.

## REST Resource and Endpoint Shape

Base path: `/v1`. JSON uses `application/json`; errors use a consistent problem object:

```json
{
  "type": "https://uabi.invalid/problems/validation",
  "title": "Invalid request",
  "status": 422,
  "code": "invalid_upload",
  "detail": "The uploaded file is not a supported image or PDF.",
  "request_id": "opaque-id"
}
```

Resource endpoints retained from the ideation:

| Method and path | Contract intent |
|---|---|
| `POST /v1/blueprints` | Upload and register original source; return blueprint ID, source digest, and accepted metadata |
| `POST /v1/blueprints/{id}/analyze` | Start idempotent asynchronous analysis |
| `GET /v1/jobs/{job_id}` | Read job state and structured failure |
| `GET /v1/jobs/{job_id}/results` | Read completed observations, topology, issues, and provenance |
| `GET /v1/blueprints/{id}/topology` | Read topology result tied to a source/revision |
| `POST /v1/blueprints/{id}/corrections` | Create a correction proposal; never mutate source or approved model |
| `POST /v1/blueprints/{id}/approve` | Approve a specified reviewed revision; requires authorized actor and expected revision |
| `GET /v1/blueprints/{id}/canonical-model` | Read canonical model and schema version |
| `POST /v1/reconstruction/2d` | Request 2D output for an explicit approved canonical revision |
| `POST /v1/reconstruction/3d` | Reserved for post-MVP; reject as unavailable until implemented |
| `GET /v1/models/status` | Read deployed model/checkpoint versions and capability status |
| `GET /health` | Liveness/readiness status with no sensitive payload |

All mutation requests include an idempotency key where retry can create duplicate work and an `expected_revision` when based on existing state. Use pagination for any future collection endpoint. Exact schemas and response examples are to be frozen as OpenAPI contracts in Phase 1 before implementation.

## Canonical Model Contract

Every model document includes:

- `schema_version`, stable `blueprint_id`, `revision_id`, parent revision when applicable, creation time, and lifecycle/review status.
- `source`: immutable source ID and digest, media type, page, image dimensions, and source metadata. Never include raw sensitive drawing bytes in API logs.
- `coordinate_system`: named source/image frame, axis convention, transform chain, calibration status, and units. Units are explicit (`px`, a named physical unit, or `unknown`). Metric geometry is only marked calibrated when grounded in a trusted dimension or human-confirmed calibration.
- `floors`: stable IDs and level ordering. MVP permits one floor; schema can represent multiple floors without claiming multi-floor UX is delivered.
- `elements`: stable IDs, kind, geometry, source references, confidence/uncertainty, provenance, and review state. Supported kinds include walls/segments, openings (door/window/unknown), room boundaries, columns, stairs, and dimensions.
- `relationships`: typed, directed or undirected links for connectivity, adjacency, containment, and access, with provenance and validation state.
- `dimensions`: value, unit, source (OCR, annotation, user, or inferred), confidence, and verification state. Inferred/unknown values never masquerade as measured dimensions.
- `changes`: append-only revision events identifying actor, operation, original and proposed values, reason, timestamp, and approval/rejection status.

Geometry observations, AI interpretations, correction proposals, and approved human edits are separate records/states. IDs remain stable across a revision when the logical element is unchanged. Schema migration must be explicit, tested, and non-destructive.

## Coordinate and Measurement Rules

- Preserve original-image coordinates and each preprocessing transform so derived geometry can map back to source pixels.
- Store geometry in a declared coordinate frame; never mix page coordinates, normalized coordinates, and physical units without explicit transforms.
- OCR of a dimension is an observation until verified; OCR output alone does not calibrate the drawing.
- A known dimension may calibrate scale only after consistency checks and an explicit confidence/verification policy.
- Conflicting or absent measurements remain flagged as uncertain/unknown; do not reconcile by silently altering geometry.

## Security and Privacy Contract

- Tenant scope is part of every blueprint, job, correction, and model revision authorization check.
- Authenticate user sessions through an OIDC-compatible boundary; authorize roles server-side. Service identities are scoped and revocable.
- Enforce upload byte/page/pixel limits, signature-based type validation, safe filenames, and isolated parsing of PDFs and image formats. Reject unsupported or malformed input explicitly. The Phase 1 inspector uses a timeout-bounded subprocess with a reduced environment; it is not an OS sandbox and does not impose an OS-level memory/CPU limit.
- Encrypt transport and stored artifacts using deployment-supported controls; credentials are managed outside source/config files and are never logged.
- Do not train from customer drawings or review edits unless the owner explicitly opts in under recorded terms. Keep dataset ingestion provenance distinct from operational upload storage.
- Preserve originals and approved revisions while the project is active. Support authorized deletion and configurable retention; document backup and derivative deletion behavior before production.
- Return stable problem codes and request IDs; do not expose internal tracebacks, secrets, or cross-tenant resource existence.
- Before production use, run parsing in an OS-restricted worker/container with filesystem, memory, CPU, and network limits; the Phase 1 subprocess boundary alone is not a production sandbox.

## Review and Concurrency

- Review UI displays original image, recognized overlays, topology issues, correction reasons, and uncertainty.
- Reviewer actions are explicit accept/reject/modify operations with actor and revision.
- Write commands carry `expected_revision`; stale writes return `409 Conflict` and require refresh/reconciliation.
- Approval creates an immutable approved revision. Subsequent edits create a child revision; rollback creates a new revision referencing the restored state.
- Only a human-authorized action changes status to verified/approved. Unreviewed and rejected predictions remain distinguishable.

## Model Experiment Contract

- Record dataset version, rights manifest, split manifest, code/config, dependency/runtime versions, random seeds where applicable, checkpoint digest, and evaluation output for every training/evaluation run.
- Compare U-Net baseline with alternatives only on a frozen, leakage-safe benchmark. Select different models per task only when measured evidence justifies added operational complexity.
- Report per-class segmentation IoU, precision/recall for detections, OCR metrics, topology issue detection, correction precision/false correction rate, room-boundary/geometric deviation, calibration, latency, and resource usage where applicable.
- No experimental result or generalization claim may be fabricated, inferred from synthetic tests, or reported without its dataset and checkpoint lineage.
