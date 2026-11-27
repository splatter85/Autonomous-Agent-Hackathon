# Agent Visualizer recovery status · November 27, 2026

The recovery branch contains 32 raster files. Seven belong to the original design packet. Twelve are byte-exact user uploads, and thirteen are new generations: two frontal expression sheets, four selected neutral yaw candidates, four downward-looking candidates and three superseded yaw attempts. The art, manifests and work-session record are part of the review branch `docs/agent-visualizer-recovery-20261127`. PR #122 had already merged the original packet at `a32e0b30f3976f4178a32cd1aed4804cf7c0f63f`. The later design decisions were inspected at `d21a2bfdd712366f0704d7c8b9cf29373ec25e84`. The earlier Windows fetch timed out.

[Work session](WORK_SESSION_20261127.md) · [asset manifest](assets/ASSET_MANIFEST_20261127.json) · [recovered upload manifest](assets/recovered-20261127/recovered-assets-manifest-20261127.json) · [generation records](assets/generated-20261127/GENERATION_RECORDS_20261127.json)

## Available and outstanding

The twelve uploads restore two Pixel eye pairs, two Pixel arms, the shared chair, two bright-room studies, seated Pixel/Atlas/Nexus, an armless Pixel body with its head attached and a square Pixel selector portrait. The first five have true alpha. The remaining seven are opaque JPEGs. Pixel’s restored 1254 × 1254 portrait differs from the previously reported 1086 × 1448 isolated head. The 1026 × 1533 Nexus JPEG is a whole opaque robot. The exact earlier RGBA Pixel head, RGBA Nexus cutout and historical expression/turn batches remain unlocated.

The two new 4 × 2 frontal sheets are expression studies. Visual review selected corrected Pixel neutral left/right, first-pass Nexus neutral left and corrected Nexus neutral right. Three superseded first-pass yaw attempts are preserved. Each character also has one working and one thinking-hard down pose, with modest pitch, a visible lowered gaze and different intensity. The Pixel pair measures 1055 × 1491 and the Nexus pair 1025 × 1534. Their transparent canvases miss the requested placements, with specks or pale edges requiring inspection. Production registration and motion are still unverified.

## Continue from the review branch

1. Fit one common workstation and camera for both room styles. Place the separate chair behind the character, align the left INTAKE printer and reserve the right tube for outbound work.
2. Overlay each selected head on its seated body and inspect silhouette, neck pivot, arm reach and alpha edges against both room backgrounds. Prepare aligned derivatives while preserving the archived bytes. Compare facial intensity at display size. Keep left/right turns neutral and use the two down poses for working and thinking hard.
3. Follow [WORKFLOW_AND_RENDERING.md](WORKFLOW_AND_RENDERING.md) for the Received, Completed and Needs review labels and activity-driven role lamps. Use [FACIAL_EXPRESSIONS.md](FACIAL_EXPRESSIONS.md) for face behavior and [BUILD_PROMPTS.md](BUILD_PROMPTS.md) for AV1–AV4. This preservation work covers art and design documentation.
