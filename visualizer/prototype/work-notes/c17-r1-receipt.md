# C17-R1 - scene repair candidate

Base: a0753737d151630675955aa3c2f5684eb1014b8f
Initial package: cf9b07e9ed2586739df2096899053a9d0b4e7525
Result: f36300f1cefe2b9b1f6b159d7367ae7e655a9f9b

Changed: scene.js, scene-calibration.json. Review indicator relocated below the tray; lamp behind hands; intake tray clipping and registered paper angle; review stack uses the shared paper face; tube/rim behind foreground arms; storage layer behind opaque desk; shared paper curl/bend contact API.

Focused verification on the combined runtime 0b66725217177c0f980ba51d0d803d10ac3d3cce: 30/30 unit tests (motion, awareness, cinematic, preview-state); eight split cycles, all four robots in both rooms; three Pixel bright-room branches (review-only, local-only, dispatch-only). Visible installed Chrome, isolated temporary profile, muted audio, virtual RAF; numerical contact checks and sampled rendered screenshots. See ../evidence/c17-focused-20261128/. No C16 full matrix or owner acceptance claimed.

Residual: fixed-camera masking and perspective are approximations; sampled captures do not certify all intermediate occlusion. Owner visual acceptance remains open.
