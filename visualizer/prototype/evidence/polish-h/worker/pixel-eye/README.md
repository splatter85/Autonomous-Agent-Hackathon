# H-D04 Pixel eye transition

A normal queued assignment arrived while Pixel held the pen clear of the paper in the Bright Studio. The head turned from thinking toward a front-facing intake glance. Both source images contributed their cyan eye paint during the blend. Four successive 16 ms samples had both view weights above .15. The two most visible images show a round emitter and a horizontal emitter in each socket. The immediate reverse transition also showed duplicate contours.

The localized Pixel renderer change keeps one authored visor pair while the head layers blend. A feathered central mask confines the extra paint to the visor. Its registration moves between the views using their existing weights. Eye shape and luminance come from the owning authored view. The underlying shell movement, gaze policy, grip geometry and attachment transforms keep their existing paths. The extra paint is hidden in settled single-view poses.

The baseline runtime is `c0a8b4c15de4ae045a6a22e9582397a16da33ec5`. Isolated comparison browsers served the candidate Pixel head module with SHA-256 `964e3ef820a4cdbe2bff31f45deeda55cede2ae1fc34cf78deb6619338077305` and the same surrounding runtime. All 13 fixed before/after crops matched byte for byte. They cover five views at center and shifted gaze, plus blink, happy and sleepy. The renderer painted all ten two-view pairs in both the regular path and the forced SVG fallback.

The independently reviewed before/after native film strips show one pair through the revised transition. At the sharpened 29,424 to 29,440 ms handoff, the measured bright-pixel center changed about 2.9 and 0.7 crop pixels in the two sockets. The corresponding baseline dominance change moved about 12.9 and 10.6 pixels. The small shape change follows Pixel’s attention and the preceding and following held appearances match.

- [Before normal-speed eye clip](native-before.webm) and [decoded frame strip](native-before.jpg)
- [After normal-speed eye clip](native-after.webm) and [decoded frame strip](native-after.jpg)
- [Before trace](before-16ms.json) and [candidate trace](candidate-16ms.json) at exact 16 ms advance
- [Normal render grid](grid.json) and [forced SVG fallback grid](grid-svg-fallback.json)

The native clips are unretimed excerpts from independent real requestAnimationFrame recordings. The [before receipt](native-before.json) and [after receipt](native-after.json) preserve their event times and served source digests. Originals remain in the Windows audit archive under `package-h/before-worker/pixel-eye-native-before` and `pixel-eye-native-after`.

## Final frozen replay

The revised module at `1ab0b9ca95767dbed7aa8f52d3c8acdf6108b1c9` has the same SHA-256 as the independently reviewed native candidate. A new ordinary-viewer run reproduced the two queued arrivals and matched both head-turn directions against c0. I inspected the matching frames and the mixed renderer grid. The replay verified all 77 served files in each source scope against the respective Git payload. Thirteen settled crops still matched byte for byte, and all ten mixed view pairs rendered.

- [Matched before and frozen images](frozen-final/matched-eyes.jpg)
- [Frozen replay and source receipt](frozen-final/receipt.json)
- [Git payload verification](frozen-final/verification.json)

Run `node qa/polish-h-pixel-eye.mjs EMPTY_OUTPUT` from the prototype directory with the Windows Playwright driver selected in `PLAYWRIGHT_MODULE`. Add `--svg-fallback` to review explicit fallback rendering.
