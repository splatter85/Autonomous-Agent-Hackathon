# C17-R2 - rig repair candidate

Base: f36300f1cefe2b9b1f6b159d7367ae7e655a9f9b
Result: ae3d3f680a5afc0bc7ed5ab4c24745585528f7b2

Changed: cast-rig.js, cinematic-rig.js, pixel-rig.js, motion.js, awareness.js. Aureus hand scale/rest wrist, inward shoulders and reduced arm lengths, rear upper-arm layer, rigid head compensation and finger curling; Atlas lower body, raised relative arm arches, wider eye opening and quicker gaze; Pixel outward elbow preference and expanded left reach. Shared hand contact origin retained.

Focused verification on the combined runtime 0b66725217177c0f980ba51d0d803d10ac3d3cce: 30/30 unit tests (motion, awareness, cinematic, preview-state); eight split cycles, all four robots in both rooms; three Pixel bright-room branches (review-only, local-only, dispatch-only). Visible installed Chrome, isolated temporary profile, muted audio, virtual RAF; numerical contact checks and sampled rendered screenshots. See ../evidence/c17-focused-20261128/. No C16 full matrix or owner acceptance claimed.

Residual: source-derived 2D anatomy and digit articulation are approximate; no guarantee of photorealistic grip in every pose. Full independent review deferred to C19.
