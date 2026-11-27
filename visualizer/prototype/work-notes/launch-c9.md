# C9 · Normal launch from Rick’s checkout

Verified on Splatter against `e5176b7da53e844d768ba054a0680fa00936be02`. The owner checkout was clean on `local/eutonos-contest-setup` at that merge commit. It contains the reviewed visualizer tree. This launch receipt covers the local checkout.

A standard-library Python static server served the checkout's `visualizer/` directory on a fresh, operating-system-selected loopback port. Windows reported PID 56488 listening only on `127.0.0.1:60007`. The workstation was left available at `http://127.0.0.1:60007/prototype/`. Port and PID describe this launch. Its local logs and receipt are in `%LOCALAPPDATA%/Temp/av-owner-launch-e5176b7-7ec28a30/` in `server.http.log`, `server.out.log`, `server.json` and `smoke.json`.

Google Chrome 158.0.8127.37 loaded the page with a fresh isolated profile. Clicking **Preview a work cycle** ran a normal-motion Pixel dispatch in 29.94 seconds. It finished with one item received, one completed, zero unresolved reviews, one dispatch and one delivery. Expanding Assignment 1 showed the receipt, work, local completion, tube release and separately confirmed delivery. Keyboard Enter closed the row. The Animation lab stayed closed, the artwork fallback stayed hidden, and the header remained **Demonstration · No live connection**.

The browser observed 26 successful same-origin page, module and artwork responses. It reported zero page errors or failed application requests. The raw server log separately recorded a 404 for Chrome's automatic `/favicon.ico` probe. The fresh browser closed after verification. The loopback server remains available to Rick.

## Preserved launch receipt

The [structured Chrome result](../evidence/owner-launch-c9/smoke.json) records the source label, counts, expanded assignment history, disclosure checks and 26 observed HTTP responses. The launch produced no screenshot. This is test evidence from the owner checkout at `e5176b7da53e844d768ba054a0680fa00936be02`, recorded after the `8993426` provenance audit and the `2fec5cbc` reviewed candidate.

The original file was `C:\Users\splat\AppData\Local\Temp\av-owner-launch-e5176b7-7ec28a30\smoke.json`. Its observed Windows creation time and last-write time were both `2026-11-27T23:32:41.1812963Z`. The preserved copy was written at `C:\Users\splat\source\repos\autonomous-agent-hackathon-visualizer-20261127\visualizer\prototype\evidence\owner-launch-c9\smoke.json`. Its observed creation and last-write times were both `2026-11-27T23:36:37.7837428Z`. Both files measure 3,426 bytes and have SHA-256 `7e015db3ce1e14b40e7f693d66a833caddedd0bc60bd1265cc15af5496793b6c`.
