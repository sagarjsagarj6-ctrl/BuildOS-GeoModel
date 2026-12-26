# Swiss Dwellings v2.0.0: UABI Dataset Assessment

**Assessment date:** 2026-12-26  
**Decision:** Do not import into the current UABI raster dataset registry or training/evaluation corpus. Retain as a candidate for a separate vector-geometry and topology benchmark after an adapter and dataset-specific rights review are approved.

## Scope and method

The source inspected was the user-provided `swiss-dwellings-v2.0.0.zip`. It was read directly as a ZIP archive; it was not extracted, edited, or copied into UABI intake. The archive digest and complete member/header inventory are recorded in [the machine-readable inventory](swiss-dwellings-v2.0.0-inventory.json). ZIP CRC checks and complete member-stream SHA-256 digests were computed. The archive MD5 agrees with the checksum published for the Zenodo v2.0.0 record.

The archive contains no README, license file, image, or other instruction-bearing document. Dataset metadata and license statements below come from the linked source record and project documentation, not from instructions in the archive.

## Verified inventory and content

| Archive member | Uncompressed bytes | Data rows | Format / SHA-256 |
|---|---:|---:|---|
| `geometries.csv` | 1,017,364,428 | 3,037,851 | UTF-8 CSV; WKT `POLYGON` geometry; `107fc165ecadc9fab57af07b2b0b06b6a67bb74a44fd1c4137d9222152842e3d` |
| `simulations.csv` | 1,501,412,344 | 347,252 | UTF-8 CSV; structured numeric/categorical features; `8c9ec6c1116cfa4bc44283d452d7de65951552d0b7a9f11dce4ec2a7da7dea2b` |

There are exactly two files and no directories. The archive is 873,463,294 bytes, SHA-256 `b383a0ac45d21526f991b42bf0af771af10904c83ef2ce7bb25dafc39d0961ab`, MD5 `d899f7d2aa73f221f465ce1dcfe72039`.

`geometries.csv` has 13 columns: `apartment_id`, `site_id`, `building_id`, `plan_id`, `floor_id`, `unit_id`, `area_id`, `unit_usage`, `entity_type`, `entity_subtype`, `geometry`, `elevation`, and `height`. All scanned geometry values are WKT polygons. The semantic entity counts are 486,842 `area`, 291,789 `feature`, 1,587,869 `separator`, and 671,351 `opening`.

Notable subtype counts include `WALL` 1,419,701; `DOOR` 325,798; `ENTRANCE_DOOR` 102,002; `WINDOW` 243,551; `ROOM` 87,239; `BEDROOM` 15,571; `KITCHEN` 109,114; `BATHROOM` 65,642; `STAIRS` 41,175; `STAIRCASE` 11,847; and `COLUMN` 20,246. Other subtypes include railing, sanitary fixtures, shafts, storage, circulation, and many specialized room/use categories. The full subtype inventory and counts are in the JSON inventory.

`simulations.csv` has 369 columns and 347,252 rows. It includes apartment/layout-level properties such as area, room count, wall-length summaries, number of doors/windows, fixture-presence flags, navigability/connectivity, daylight/sun/view/noise summaries, and derived geometry summaries. It does not contain observed dimension strings, dimension-line boxes, or OCR word annotations. These are structured geometry/simulation records, not drawing-image labels.

### Original blueprint availability

The supplied v2.0.0 ZIP contains no raster images, PDFs, CAD files, SVGs, IFC, or other source drawing files. It contains structured WKT polygons and derived simulation fields only. The WKT coordinates are described by the project documentation as metric geometry; the CSV itself does not provide an image-to-vector transform or pixel/page coordinate frame. The data therefore cannot serve as original blueprint image evidence for U-Net perception or OCR evaluation.

## Provenance and rights

The source is Zenodo record [10.5281/zenodo.7215005](https://zenodo.org/records/7215005), titled *Swiss Dwellings: A large dataset of apartment models including aggregated geolocation-based simulation results*. The local archive's published checksum match supports that it is the record's v2.0.0 archive. Project context and geometry description are available from the [Swiss Dwellings project page](https://archilyse.standfest.science/swiss-dwellings).

The record identifies the dataset license as [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). CC BY 4.0 permits commercial reuse, adaptation, and redistribution subject to attribution, license notice/link, and indication of changes. The archive itself does not contain a license file. The rights register records the evidence and the limits of this conclusion. A rights reviewer must still assess third-party rights, privacy, moral rights, provenance of the underlying buildings, and the exact proposed use before corpus ingestion; an open dataset license is not a finding that every underlying right is extinguished.

## UABI compatibility

| UABI component / contract | Direct compatibility | Required work or limitation |
|---|---|---|
| Phase 2 dataset registry | None for direct intake | Registry accepts validated PNG/JPEG/TIFF/PDF sources and rejects CSV/ZIP. Preserve original archive outside intake until a vector source kind and validation path exist. |
| Annotation taxonomy 0.1.0 | Partial semantic correspondence | `separator/WALL` can map to wall; opening `DOOR`/`ENTRANCE_DOOR` and `WINDOW` can map to opening labels; area room subtypes can map to coarse `space/room`; stairs and columns have likely matches. Preserve source subtype separately. Do not map fixture/rail/shaft subtypes into unrelated labels. |
| Annotation geometry | Not directly compatible | Source polygons use local metric WKT coordinates; annotation contracts require page-linked pixel or PDF-point coordinates, source digest, page index and bounded geometry. No source drawing or transform exists to derive those coordinates. A distinct vector-coordinate frame/units contract is required. |
| Existing perception dataset loader and mask generation | Not compatible directly | Loader expects raster pages and adjudicated annotations in raster/page coordinates. Rendering these polygons would create derived images and cannot be represented as original-drawing evidence. A vector loader/adapter is needed for geometry-only experiments. |
| Split implementation | Compatible conceptually, not at row granularity | Any future split must keep connected records for the same `building_id` and `source_lineage` together. Rows from one building/apartment cannot be split independently. Define stable source lineage and deduplicate before freezing a manifest. |
| Perception output contract | Not directly compatible | UABI output is source-page grounded. Swiss records can inform a new structured geometry result, but no page/source image reference exists. |
| OCR observation contract | No compatibility | No raw text, word confidence, text polygons, OCR engine provenance, or dimension text. Semantic `entity_subtype` is not OCR output or OCR ground truth. |
| Dimension evaluation | Partial geometry only | Height/elevation fields and simulation wall-length summaries exist, but there are no dimension annotations, rendered dimension strings, units on each field, or text-to-geometry correspondence. Do not treat these values as OCR labels. |

Potential adapter mappings are candidates, not approved annotations: `separator/WALL` → `wall_segment/wall`; `opening/DOOR` or `ENTRANCE_DOOR` → `opening/door`; `opening/WINDOW` → `opening/window`; room-like `area` subtypes → `space/room`; `feature/COLUMN` → `column`; and `feature/STAIRS` or `STAIRCASE` → `stair`. Original entity type/subtype, source IDs, WKT, height/elevation, and provenance must remain intact. Avoid placing subtype names into OCR `raw_text`.

## Dataset import recommendation

**Do not import this archive into the current registry, raster training corpus, or U-Net/OCR evaluation set.** The registry's supported media and the existing loader cannot represent these records faithfully, and the archive does not contain image evidence. No dataset files were imported and no model was trained.

Keep the dataset as a separate, rights-reviewed candidate for structured geometry and topology evaluation. Before such use, implement and review a vector-aware manifest/loader with explicit metric coordinate frame, source IDs, geometry validity checks, subtype preservation, lineage-safe splits, and provenance/rights fields. Derived renderings must be labelled as derived/synthetic inputs and cannot count as real-world image perception evidence under current governance policy.

## Benchmark coverage and gaps

| Evaluation area | Swiss Dwellings coverage | Additional evidence needed |
|---|---|---|
| Walls and structural elements | Vector wall polygons; columns and stairs; no source-image appearance | Rights-cleared real drawing pages with adjudicated wall/column/stair polygons or centerlines and source transforms. |
| Room segmentation | Room/use polygons and subtype semantics | Real raster/PDF plans with page-grounded room boundaries, difficult/ambiguous cases, and independent review. |
| Door/window detection | Structured door, entrance-door, and window polygons | Real drawing images with visible symbol/bounds annotations and source page coordinates. |
| Architectural OCR | No OCR observations or dimension strings | Rights-cleared plans with raw word text, confidence-independent human transcription, polygons, room-label and dimension ground truth. |
| Topology/room adjacency | Geometry and layout connectivity/simulation features may support derived graph checks | Validated adjacency/access ground truth tied to source geometry; clarify whether labels are derived or independently annotated. Swiss is the strongest candidate for this track after adapter validation. |
| Geometry/dimension evaluation | Metric vector polygons and some height/elevation and summary measurements | Explicit units and source-grounded dimension-line/value annotations; independent surveyed/verified measures for accuracy evaluation. |

No performance metrics are reported: no benchmark was run and no model was trained.

## Prioritized acquisition plan

1. **First priority: commissioned or donated contemporary plans with explicit rights.** Obtain source files and a written grant covering commercial use, modification, ML training, evaluation, redistribution of benchmark derivatives, attribution, and provenance. Include diverse building types and legible plus degraded scans. Use a rights reviewer and annotator agreement process.
2. **Near-term archival OCR/visual benchmark candidate: HABS/HAER/HALS drawings from the Library of Congress.** The LOC collection includes digitized measured drawings and rights guidance; review each item and its rights/credit line individually, retain item URLs and download digests, and exclude any restricted or unclear item. This is a candidate, not yet acquired or approved. See [LOC rights and access](https://www.loc.gov/rr/print/res/rights.html) and [HABS/HAER/HALS collection](https://www.loc.gov/collections/historic-american-buildings-landscapes/). Historical plans do not replace modern-plan coverage.
3. **Swiss Dwellings v2.0.0:** reserve for a separate vector geometry/topology track after the adapter and rights review described above; not for OCR or image perception.
4. **Do not use noncommercial sources in commercial training/evaluation.** CubiCasa5K states CC BY-NC 4.0 in its [repository license](https://github.com/BKousha/CubiCasa5k/blob/master/LICENSE). FloorPlanCAD's published dataset page identifies CC BY-NC 4.0 and notes the authors do not own the drawings' copyright ([dataset page](https://floorplancad.github.io/)). These may be research leads only where the intended use is compatible and rights are separately confirmed.
5. **Keep synthetic data separate.** Structured3D is synthetic and its terms restrict use to non-commercial research; it is not evidence of real-world performance and is unsuitable for the commercial corpus ([project](https://structured3d-dataset.org/), [terms](https://huggingface.co/datasets/Structured3D/Structured3D/blob/main/README.md)).

For every acquisition, preserve immutable source bytes, URL/acquisition date, file digests, license/terms version, rights decision and reviewer, source lineage/building IDs, annotation version, and frozen building-level split assignment.

## Completion status

This assessment completes the requested inspection and recommendation only. It does not complete dataset acquisition, rights approval, adapter implementation, annotation, benchmark execution, or any Phase 3 acceptance gate. `plan.md` was not changed.
