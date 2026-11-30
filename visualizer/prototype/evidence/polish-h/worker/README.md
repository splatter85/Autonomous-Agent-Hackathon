# Package H Worker render review

Windows Splatter ran Chromium 156.0.8078.4 through private loopback servers. The baseline is `fb7ffdce9b70f725c30095f1104c3e2c07daec63`. Its additional Package G memory record leaves the published `327ab5b` runtime intact. These sessions use only demonstration or labeled fixture data.

## Physical contact and anatomy

The baseline operating harness completed all 28 cases, with 9,963 trace samples and 2,744 native screenshots. It sampled before and after phase, grip and depth changes and kept local completion, review and dispatch as separate outcomes. The original run and all pre/post screenshots are retained in the Windows audit archive under `package-h/before-worker/work`. These selected actual frames show the work/prop contacts for each design.

- [Pixel](pixel-contacts.jpg)
- [Sonny](nexus-contacts.jpg)
- [Atlas](atlas-contacts.jpg)
- [C-3PO](aureus-contacts.jpg)
- [Baseline case receipt](before-worker-audit.json)

The separate pose census executed 141 supported public cases. Pixel and Sonny each contributed 38, Atlas 37 and C-3PO 28. Atlas has no separate tilting head. C-3PO's fixed-view face includes gaze and blink while its Studio excludes expression swaps. Baseline pose shots and pose/face/joint sheets are in `package-h/before-worker/poses` in the Windows audit archive.

## H-R01 Atlas expression refinement

Some differently named expressions used identical painted optic geometry. Atlas now uses subtle registered lens shifts and size changes. Sleepy holds a partial lid. Transient blink and the ordinary sleeping performance retain the existing full closure. The fixed shell and aperture still bound gaze and the musical dip.

The focused Chromium driver saved 30 matched crops across the baseline and candidate, with separate served source hashes in the receipt. The candidate optic source hashes match frozen H runtime `c0a8b4c15de4ae045a6a22e9582397a16da33ec5`. All ten current expression crops differ. Neutral, blink, actual idle sleep and the working preset match across baseline and candidate. The sleepy image matches with reduced motion selected and remains distinct from blink.

- [Expression comparison](atlas-optic-expressions.jpg)
- [Blink, idle and reduced-motion comparison](atlas-optic-interactions.jpg)
- [Matched-run hashes and states](atlas-optic-receipt.json)

An independent reviewer inspected both comparison sheets and the full native working scene. The new differences read as optic and lid movement. The shell, normal work view and complete sleep/blink behavior stayed consistent in the inspected samples.

From the prototype directory run `node qa/polish-h-worker-optic.mjs EMPTY_OUTPUT` with the installed Windows Playwright driver selected in `PLAYWRIGHT_MODULE`.
