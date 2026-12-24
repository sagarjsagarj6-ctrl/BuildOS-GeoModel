PROJECT: UNIVERSAL ARCHITECTURAL BLUEPRINT INTELLIGENCE
(UABI)
PROJECT VISION
Build a completely independent, modular AI system
that can understand, analyze, correct, reconstruct and
interpret real-world architectural blueprints.
The system must handle imperfect architectural
drawings, including:
• Hand-drawn floor plans.
• Pencil sketches.
• Scanned drawings.
• Photographed blueprints.
• Low-resolution architectural plans.
• Noisy and faded drawings.
• Inconsistent wall lines.
• Broken and disconnected walls.
• Overlapping lines.
• Ambiguous room boundaries.
• Missing or unclear architectural annotations.
• Inconsistent dimensions.
• Complex room connections.
The system must not simply recognize objects from an
image.
It must understand the architectural and spatial
relationships represented by the drawing.
PRIMARY PIPELINE
Raw Blueprint Image
→ Image Preprocessing
→ Architectural Perception
→ Element Recognition
→ Topology Extraction
→ Topology Validation
→ Correction Suggestions
→ Clean Vector Reconstruction
→ Human Verification
→ Canonical Architectural Model
→ Editable 2D Reconstruction
→ 3D Geometry Reconstruction.
CORE ARCHITECTURAL PRINCIPLE
Build an independent system with its own:
• Source repository.
• Training environment.
• Dataset management.
• Annotation infrastructure.
• Model architectures.
• Model checkpoints.
• Inference services.
• Geometry algorithms.
• API services.
• Testing infrastructure.
• Documentation.
• Deployment configuration.
Do not make this project dependent on MORQEN,
BuildOS, Campus Edition or any other application.
These applications will be external consumers of this
system.
TECHNICAL APPROACH
Use a hybrid architecture.
Computer Vision:
• Semantic segmentation.
• Object detection.
• Image classification where necessary.
• Line and corner detection.
• Architectural symbol recognition.
Image processing:
• OpenCV.
• NumPy.
• Pillow.
• Image deskewing.
• Denoising.
• Perspective correction.
• Contrast enhancement.
Spatial intelligence:
• Graph representations.
• Node and edge relationships.
• Room boundary extraction.
• Wall connectivity.
• Geometric constraints.
• Spatial topology validation.
Reconstruction:
• Vector geometry.
• Polygon operations.
• Computational geometry.
• Parametric architectural structures.
• 2D and 3D geometry generation.
OCR:
• Room names.
• Dimensions.
• Measurements.
• Labels.
• Annotations.
Backend:
• Python.
1
• FastAPI.
• Pydantic.
FINAL PRODUCT REQUIREMENTS
• Appropriate asynchronous job processing.
Model development:
• PyTorch.
• Experiment tracking.
• Dataset versioning.
• Checkpoint versioning.
• Reproducible training and evaluation.
Choose the best architecture through experiments. Do
not assume every capability needs a separate
deep-learning model.
NON-NEGOTIABLE RULES
1. Never replace a real uploaded drawing with a demo
template.
2. Never fabricate missing walls, rooms, dimensions or
openings.
3. Never silently alter the topology of an original
drawing.
4. Never treat image enhancement as architectural
understanding.
5. Never treat a visually plausible redraw as proof of
geometric correctness.
6. Every inferred correction must preserve its original
source and confidence.
7. Every uncertain interpretation must be reviewable
by a human.
8. Preserve the original image and every approved
revision.
9. Never claim model training or accuracy without
actual experiments.
10. Use datasets and checkpoints with verified
commercial-use rights.
11. Keep the canonical architectural representation
independent of any particular application.
12. Ensure the 2D and 3D outputs originate from the
same verified geometry.
13. Maintain automated tests and documented
acceptance criteria for every phase.
The completed system must:
• Understand imperfect blueprint images.
• Recognize architectural elements.
• Extract spatial relationships.
• Identify topology errors.
• Suggest appropriate corrections.
• Generate clean vector drawings.
• Support human correction and approval.
• Produce a structured canonical architectural
representation.
• Generate editable 2D geometry.
• Generate corresponding 3D geometry.
• Preserve dimensions, coordinates, provenance and
revisions.
• Expose functionality through documented APIs and
SDKs.
• Support independent deployment and model
upgrades.
DEVELOPMENT PROCESS
Build in 12 phases.
Complete each phase independently.
For every phase:
1. Inspect existing work.
2. Establish technical requirements.
3. Implement the required functionality.
4. Write automated tests.
5. Run the tests.
6. Document actual results.
7. Record limitations.
8. Provide a GO / BLOCKED decision.
9. Wait for approval before starting the next phase.
Do not skip phases or mark incomplete work as
complete.
The objective is a reliable, reusable architectural
intelligence technology, not a visual demonstration.
2
UABI PHASE 1 — TECHNICAL RESEARCH AND SYSTEM ARCHITECTURE
Act as a senior Computer Vision architect, machine learning
engineer and computational geometry engineer.
Your task is to research and design the complete architecture
of Universal Architectural Blueprint Intelligence (UABI).
Do not begin model training yet.
1. Research the problem
Investigate the difficulties of interpreting real-world
architectural drawings, particularly hand-drawn plans.
Study:
• Broken wall lines.
• Incomplete boundaries.
• Ambiguous intersections.
• Overlapping strokes.
• Room connectivity.
• Door and window ambiguity.
• Incorrect dimensions.
• Missing information.
• Irregular room shapes.
• Multi-floor drawings.
• Different architectural drawing styles.
2. Research technical solutions
Evaluate:
• U-Net.
• U-Net with pretrained encoders.
• DeepLabV3+.
• SegFormer.
• Mask R-CNN or other instance segmentation approaches.
• Object detection.
• Hough and line-based methods.
• Graph neural networks where justified.
• Graph-based topology validation.
• Constraint-based geometric repair.
• Vector reconstruction algorithms.
Explain which tasks should use trained AI models and which
should use deterministic algorithms.
3. Design the architecture
Design these independent subsystems:
A. Image preprocessing.
B. Architectural perception.
C. Semantic recognition.
D. Topology extraction.
E. Topology validation.
F. Correction recommendation.
G. Vector blueprint reconstruction.
H. Human verification.
I. Canonical architectural representation.
J. 2D reconstruction.
K. 3D geometry reconstruction.
L. API and SDK.
4. Define the canonical intermediate representation
Design a representation that can contain:
• Source image metadata.
• Coordinates and coordinate systems.
• Walls and wall segments.
• Nodes and intersections.
• Doors and windows.
• Room polygons.
• Room adjacency.
• Dimensions and units.
• Floors.
• Stairs.
• Columns.
• Structural relationships.
• Confidence values.
• Inference provenance.
• Correction history.
• Human approval status.
• Revision information.
5. Research dataset rights
Identify potential datasets and document their licenses and
permitted commercial uses.
Do not assume academic research permission allows
commercial product usage.
6. Design project infrastructure
Create an independent repository structure and separate
training and inference environments.
Plan for CPU development and cloud GPU training.
Deliverables
• Technical research report.
• Architecture diagram.
• Model comparison.
• Algorithm comparison.
• Dataset licensing report.
• Canonical data schema.
• Repository structure.
• API architecture.
• Risk register.
• Phase 2 implementation plan.
Acceptance criteria
The architecture must address the entire
image-to-verified-geometry pipeline.
Provide a GO / BLOCKED report.
Wait for approval before Phase 2.
3
UABI PHASE 2 — DATASET ENGINE AND ANNOTATION
INFRASTRUCTURE
Build a reproducible dataset and annotation system for architectural blueprint intelligence.
Objective
Create a legally usable, diverse dataset representing real architectural drawings, especially imperfect
hand-drawn plans.
Tasks
1. Identify datasets with clear commercial permissions.
2. Record source, license and usage restrictions.
3. Build a dataset ingestion pipeline.
4. Support PNG, JPEG, TIFF and multipage PDF inputs.
5. Create a consistent annotation taxonomy.
6. Create polygon and mask annotation formats.
7. Support wall, door, window, room, stair and column annotations.
8. Annotate room adjacency and wall connectivity.
9. Record uncertain and ambiguous elements.
10. Create human-review workflows for annotations.
11. Validate image and annotation consistency.
12. Split data into training, validation and testing sets without source/building leakage.
13. Record annotation provenance and dataset versions.
Important
Do not assume all drawings are clean.
Include examples with:
• Disconnected lines.
• Overlapping strokes.
• Skewed images.
• Poor contrast.
• Unclear room boundaries.
• Handwritten labels.
• Inconsistent symbols.
Do not invent annotation labels to make an image appear complete.
Deliverables
• Dataset management pipeline.
• Annotation schema.
• Annotation interface or integration.
• Dataset validation tools.
• Dataset version metadata.
• Licensing documentation.
• Initial dataset report.
Acceptance criteria
4
Training data must be traceable, legally usable, validated and suitable for the planned recognition tasks.
UABI PHASE 3 — ARCHITECTURAL BLUEPRINT PERCEPTION
Build the first genuine computer vision recognition pipeline.
Objective
Interpret the visual contents of imperfect architectural drawings.
Tasks
1. Build image preprocessing.
2. Implement image deskewing and enhancement.
3. Implement semantic segmentation baseline.
4. Implement architectural object detection where necessary.
5. Recognize wall regions and wall lines.
6. Recognize doors and windows.
7. Identify room regions.
8. Detect columns and stairs where supported by data.
9. Integrate OCR for labels and dimensions.
10. Return confidence and uncertainty for every prediction.
Model requirements
Start with a U-Net baseline and compare suitable alternatives experimentally.
Do not combine every architectural class into one model if separate detectors or specialist models
produce better results.
Output
Return recognized elements with:
• Element type.
• Mask or polygon.
• Bounding geometry.
• Source coordinates.
• Confidence.
• Model version.
• Source image reference.
Acceptance criteria
Run genuine inference on unseen drawings. Save predictions and evaluation evidence. No fabricated
model results.
5
UABI PHASE 4 — TOPOLOGY UNDERSTANDING ENGINE
Build an architectural spatial topology engine.
Objective
Understand how detected architectural elements connect and form spaces.
Tasks
1. Convert recognized wall lines and regions into graph structures.
2. Identify wall endpoints and intersections.
3. Identify wall connectivity.
4. Extract closed room boundaries.
5. Identify adjacent rooms.
6. Identify potential door connections.
7. Identify disconnected wall segments.
8. Identify overlapping and duplicate geometry.
9. Detect invalid polygons and self-intersections.
10. Analyze room enclosure and connectivity.
11. Support irregular and non-rectangular rooms.
12. Preserve uncertainty and source provenance.
Graph representation
Nodes:
• Corners.
• Intersections.
• Wall endpoints.
• Openings.
Edges:
• Wall segments.
• Connections.
• Room boundaries.
Faces:
• Rooms.
• Enclosed regions.
Relationships:
• Adjacency.
• Connectivity.
• Containment.
• Access between spaces.
Acceptance criteria
The engine must generate a graph from actual recognition results and identify topology issues in test
drawings.
Do not assume every disconnected line is an error. Some drawings intentionally contain openings or
incomplete architectural information.
6
UABI PHASE 5 — TOPOLOGY VALIDATION AND CORRECTION ENGINE
Build an intelligent correction system for architectural drawings.
Objective
Detect structural inconsistencies and recommend corrections without silently inventing architectural
information.
Tasks
1. Create geometric validation rules.
2. Detect small gaps between potentially connected walls.
3. Detect duplicate and overlapping wall segments.
4. Detect inconsistent intersections.
5. Detect invalid room polygons.
6. Detect contradictory spatial relationships.
7. Detect possible missing connections.
8. Identify ambiguous wall and opening classifications.
9. Generate candidate corrections.
10. Calculate correction confidence.
11. Record original geometry and proposed geometry.
12. Support accepting, rejecting and modifying corrections.
Correction methods
Use a hybrid of:
• Deterministic geometric rules.
• Graph algorithms.
• Constraint-based optimization.
• Learned repair suggestions where appropriate.
Important
A geometrically valid correction is not necessarily architecturally correct.
For example, a gap could represent an intentional opening rather than a broken wall.
Never silently close all gaps.
Never invent dimensions.
If multiple interpretations are possible, return alternatives and require human review.
Output
Every proposed correction must include:
• Original element.
• Proposed change.
• Reason.
• Confidence.
• Constraint validation result.
• Source coordinates.
• Review requirement.
Acceptance criteria
Demonstrate detection and correction suggestions on genuine imperfect drawings. Preserve the original and
allow full rollback.
7
UABI PHASE 6 — VECTOR BLUEPRINT RECONSTRUCTION
Build a clean blueprint reconstruction engine.
Objective
Redraw the interpreted architectural plan as a structured vector drawing.
Tasks
1. Consume the topology graph.
2. Consume validated geometry.
3. Consume accepted correction proposals.
4. Reconstruct wall boundaries.
5. Reconstruct door and window positions.
6. Generate room polygons.
7. Add room labels when supported by OCR or human input.
8. Add dimensions only when reliably sourced or explicitly provided.
9. Preserve scale and coordinate transformations.
10. Generate SVG or another appropriate vector representation.
11. Generate structured JSON geometry.
12. Generate a visual comparison between original and reconstructed drawings.
Important
The reconstruction must not simply trace the original image and present it as editable geometry.
All major architectural elements must be represented as editable vector objects.
Distinguish:
• Original observations.
• Model interpretations.
• Automatically proposed changes.
• Human-approved corrections.
Acceptance criteria
Generate a clean, editable blueprint from actual input drawings and preserve a link to every source
element.
8
UABI PHASE 7 — HUMAN VERIFICATION AND CORRECTION SYSTEM
Build an interactive review workflow.
Objective
Allow humans to validate and correct AI interpretations before geometry is treated as verified.
Tasks
1. Display the original blueprint.
2. Display the reconstructed blueprint.
3. Overlay detected elements.
4. Highlight uncertain geometry.
5. Highlight topology conflicts.
6. Show correction suggestions and reasons.
7. Allow users to accept or reject suggestions.
8. Allow manual wall editing.
9. Allow room boundary editing.
10. Allow door and window classification.
11. Allow room renaming.
12. Allow dimensions to be corrected.
13. Maintain undo and redo.
14. Maintain a full correction history.
15. Save approved revisions.
Review states
• Detected.
• Needs review.
• Suggested.
• Accepted.
• Rejected.
• Manually corrected.
• Verified.
Learning feedback
Store human corrections as labelled feedback for future model improvement.
Do not automatically retrain production models from unverified user edits.
Acceptance criteria
A human must be able to inspect and correct ambiguous interpretations before approving the
architectural representation.
9
UABI PHASE 8 — CANONICAL ARCHITECTURAL REPRESENTATION
Build the authoritative structured representation of a verified architectural drawing.
Objective
Create a technology-independent architectural data model that can be consumed by different
applications and reconstruction engines.
Tasks
1. Define versioned data schemas.
2. Represent floors and levels.
3. Represent walls and wall segments.
4. Represent doors and windows.
5. Represent rooms and polygons.
6. Represent columns and stairs.
7. Represent dimensions and units.
8. Represent adjacency and connectivity.
9. Represent geometry and coordinate systems.
10. Preserve source provenance.
11. Preserve confidence and review status.
12. Preserve revision history.
13. Validate references and geometry.
14. Support JSON serialization and deserialization.
15. Provide schema migration and compatibility.
Acceptance criteria
All verified elements must exist in one coherent representation.
2D and 3D generation must consume this same representation rather than separately interpreting
the original image.
10
UABI PHASE 9 — EDITABLE 2D ARCHITECTURAL RECONSTRUCTION
Build a reusable 2D reconstruction engine.
Objective
Convert the canonical architectural model into editable 2D plans.
Tasks
1. Generate accurate wall geometry.
2. Support wall thickness.
3. Generate room polygons.
4. Place doors and windows.
5. Generate wall openings.
6. Generate room labels.
7. Generate dimension annotations.
8. Support multiple floors.
9. Support irregular and non-rectangular layouts.
10. Preserve scale and coordinate accuracy.
11. Support editable vector output.
12. Support geometry export.
Acceptance criteria
The output must be editable and traceable to the canonical model. It must not use the original
blueprint image as a substitute for reconstructed geometry.
11
UABI PHASE 10 — 3D ARCHITECTURAL GEOMETRY RECONSTRUCTION
Build a 3D geometry generation engine using the canonical architectural model.
Objective
Generate corresponding 3D building geometry from verified 2D architectural structures.
Tasks
1. Convert wall geometry into 3D wall meshes.
2. Apply wall heights and thicknesses when available.
3. Generate actual door openings.
4. Generate actual window openings.
5. Generate floors and slabs.
6. Support multiple levels.
7. Support stairs and columns where represented.
8. Preserve spatial alignment.
9. Support irregular wall polygons.
10. Validate mesh geometry.
11. Support export to suitable 3D formats.
12. Preserve relationships to canonical element IDs.
Important
Do not use fixed demo houses, image planes or unrelated template geometry as the generated
result.
Unknown heights and dimensions must remain configurable or marked as missing.
Acceptance criteria
The 3D structure must be generated from the same verified geometry as the 2D plan, with
measurable alignment between them.
12
UABI PHASE 11 — UNIVERSAL API AND SDK
Expose the complete system as an independent integration service.
Objective
Allow external applications to submit blueprints, review results and consume verified architectural
geometry.
API endpoints
• POST /v1/blueprints
• POST /v1/blueprints/{id}/analyze
• GET /v1/jobs/{job_id}
• GET /v1/jobs/{job_id}/results
• GET /v1/blueprints/{id}/topology
• POST /v1/blueprints/{id}/corrections
• POST /v1/blueprints/{id}/approve
• GET /v1/blueprints/{id}/canonical-model
• POST /v1/reconstruction/2d
• POST /v1/reconstruction/3d
• GET /v1/models/status
• GET /health
Requirements
1. Versioned JSON contracts.
2. Authentication and authorization.
3. Asynchronous processing.
4. Job status tracking.
5. Upload validation.
6. Error handling.
7. Rate limiting.
8. Model version tracking.
9. SDK for common integration workflows.
10. API documentation.
11. Independent deployment.
12. Backward compatibility.
Independence
The service must not depend on a consumer application's database or frontend.
Consumer applications own their users, projects, editing workflows and business logic.
Acceptance criteria
Demonstrate integration through a separate test application without importing the AI engine's
internal Python modules.
13
UABI PHASE 12 — END-TO-END VALIDATION AND PRODUCTION
READINESS
Perform a complete evaluation of the independent
architectural blueprint intelligence system.
Test cases
1. Clean architectural drawings.
2. Hand-drawn plans.
3. Broken wall lines.
4. Overlapping lines.
5. Skewed images.
6. Low-resolution drawings.
7. Irregular room shapes.
8. Missing dimensions.
9. Ambiguous openings.
10. Multiple floors.
11. Contradictory annotations.
12. Complex room connectivity.
Validate each stage
• Image preprocessing.
• Architectural recognition.
• Topology extraction.
• Topology validation.
• Correction recommendations.
• Vector reconstruction.
• Human review.
• Canonical model.
• 2D geometry.
• 3D geometry.
• API integration.
Measure
• Per-class segmentation IoU.
• Precision and recall.
• Object detection performance.
• Topology error detection.
• Correction precision.
• False correction rate.
• Room boundary accuracy.
• Geometric deviation.
• 2D/3D alignment.
• Processing latency.
• Memory usage.
• Failure and recovery behavior.
Deployment
Prepare:
• Inference service.
• Training environment.
• Model registry.
• Versioned checkpoints.
• Containerized deployment.
• Monitoring.
• Logging.
• Authentication.
• Documentation.
• SDK release.
Final acceptance
The system must demonstrate successful processing of
representative real-world drawings, human-approved
corrections, valid canonical geometry, editable 2D
reconstruction and corresponding 3D geometry.
Do not declare production readiness without
documented evidence.
Produce a final limitations and readiness report.
14