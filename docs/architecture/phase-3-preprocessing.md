# Phase 3 preprocessing

`uabi_image_io.preprocessing.prepare_image` implements deterministic raster intake
for perception. It keeps the input immutable and returns pixels plus source/output
dimensions, source reference and SHA-256, a 3×3 source-to-processed matrix and its
inverse, parameters, quality signals, warnings, and preprocessing version.

EXIF orientation is applied when present. Deskew is applied only when the Hough
line estimate has at least three sufficiently long near-horizontal lines and its
magnitude is between 0.25° and 12°. Denoising is conditional on measured high
frequency variation; CLAHE is conditional on low contrast spread. Adaptive
thresholding is opt-in. Perspective correction is supported only with four
caller-provided source-pixel page corners. This implementation does not infer a
page quadrilateral. Scaling is down-only and bounded by `max_side`. Cropping uses
`crop_prepared`, which composes offsets into the same transform.

Coordinates passed to mapping helpers are `(x, y)` pixel coordinates. Raster
source coordinates use the repository's top-left source-pixel frame. PDF rendering
is not implemented here; callers must retain the existing PDF page coordinate
contract and pass a rendered page with an explicit page-local source reference.
NumPy array inputs are interpreted as BGR (or grayscale/RGBA) pixel arrays.
No processing output is a semantic recognition result. Quality measurements are
diagnostics, not an accuracy claim.

Resource limits cover source bytes, decoded source pixel count, and maximum output
side. The existing isolated upload inspector remains the first file validation
boundary. Deployment workers still need OS-level CPU/memory limits as described
in the system contract.
