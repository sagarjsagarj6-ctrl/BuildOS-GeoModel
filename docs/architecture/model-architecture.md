# Phase 3 model architecture

The baseline implementation is a configurable PyTorch U-Net in
`training.perception.segmentation`. Its class vocabulary is background, wall,
door, window, room, column, and stair. The initial encoder is randomly initialized;
no pretrained weights are selected because no checkpoint with reviewed commercial
rights is available. PyTorch is isolated in the optional `training` dependency
group and is not added to the API runtime.

The taxonomy adapter maps only wall, door, window, room, column, and stair labels.
It accepts adjudicated annotations only and rasterizes polygon geometries. Lines,
endpoints, corners, intersections, dimensions, text, quality marks, ambiguous
labels, unknown labels, and unsupported geometry remain skipped and auditable;
they are not coerced into segmentation classes. Wall centerlines and endpoints,
OCR, and instance separation require separate methods and are not claimed by this
semantic baseline.

The governed loader and training loop are implemented but have not run against a
real corpus. The inference adapter supports CPU/GPU placement only after a
digest-checked checkpoint with mandatory training lineage is supplied; no such
checkpoint is present, so recognition is unavailable. The initial objective
combines cross-entropy and multiclass Dice to handle class imbalance, but the
choice has not been compared experimentally. No performance claim is made.
