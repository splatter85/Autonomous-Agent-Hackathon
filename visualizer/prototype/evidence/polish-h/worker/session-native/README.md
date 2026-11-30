# Ordinary viewer real-time recording

Windows Splatter recorded 91.48 seconds of the assembled ordinary viewer in Chromium 156.0.8078.4. This was a fresh private loopback session with a real requestAnimationFrame clock. The operator actions and landmarks were scheduled over 90 wall-clock seconds. Physical audio output was muted for the run.

The recording starts at the quiet workstation. Pixel brings out the spinning top, puts it away when a local work cycle arrives, handles the intake paper and writes on the mat. After the pause at 43 seconds and resume at 46 seconds, the local result stays with the desk. Pixel returns to chin-in-hand, relaxed, tapping and patient idle poses. The atmosphere toggle removes the sky presentation while ordinary idle continues.

[Recording contact sheet](recording-sheet.jpg) samples the actual VP9 recording every five seconds. [Clock, event and source receipt](receipt.json) identifies every captured landmark and pins the served bytes. The [media probe](recording-probe.json) confirms the encoded duration. The SHA-256-pinned WebM remains in the Windows audit archive under `package-h/before-worker/h5-native/video`.

Run `node qa/polish-h-session-review.mjs EMPTY_OUTPUT --native-only` from the prototype directory with the installed Windows Playwright driver selected in `PLAYWRIGHT_MODULE`.
