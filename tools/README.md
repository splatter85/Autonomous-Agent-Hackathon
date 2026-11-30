# Tools

Repository tooling. EUTONOS adds its managed project wrapper here.

- Package the canonical viewer with `visualizer/export_viewer.py --revision FULL_COMMIT --destination NEW_DIRECTORY`. The exporter verifies Git-pinned runtime files and preserves entry-owned settings on an explicit refresh. [Distribution guide](../visualizer/RUNTIME_DISTRIBUTION.md)
- Serve the pinned copy with the Hermes entry's read-only `desk_view.py --root DESK --serve --viewer DIRECTORY`. Its numeric-loopback HTTP response supplies the observation settings for that run. [Desk view setup and qualification](../docs/DESK_VIEW.md)
- `make_viewer_bundle.py` builds a fresh Hermes compatibility copy from a working tree, with enabled Hermes settings, its own bundle manifest, credits and scrubbed provenance. Keep entry-level attribution alongside the managed release viewer. [Compatibility bundle and credits](../docs/DESK_VIEW.md#hermes-compatibility-bundle-and-credits)
- `feed.py --desk DESK --schedule tools/feed-schedules/gauntlet-20m-hermes.json --log FEED.jsonl [--dry-run]` sends a paced schedule of ordinary receiving jobs to a disposable desk (its loopback Mailpit and desk-drop folder only), each item at most once across restarts, and stops on the desk's STOP. Not for the live desk.
- `skills_diff.py snapshot --hermes-home H --out snap.json` and `skills_diff.py diff before.json after.json` record and compare skill files (paths, sizes, hashes only) and `.usage.json` records of a disposable Hermes home, read only. Creation and patching are reported apart from reuse, which stays UNKNOWN unless a usage record shows it.
