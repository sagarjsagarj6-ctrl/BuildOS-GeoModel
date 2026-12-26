# UABI synthetic plans v1.0
500 procedurally generated single-floor plans: train 350, val 75, test 75. No third-party drawings or data.
Per plan: images/*.jpg, masks/*.png (class ids in classes.json), annotations/*.json (nodes, walls, openings, rooms, adjacency, stairs, columns, labels, dimensions, defects).
Masks and wall geometry show the intended architecture: walls stay continuous where the drawing has a broken line (listed under defects).
mm_per_px is the true synthetic scale; some written dimensions are deliberately wrong (contradictory=true).
Limits: not real hand drawings; only rectilinear walls (before skew); no multi-floor, curved or diagonal walls, perspective photos; simple symbols; script font, not real handwriting.
Do not use synthetic test scores as evidence of real-world accuracy.
Regenerate: python gen.py (set ROOT inside; needs opencv, numpy, shapely).
