# Tools

Repository tooling. EUTONOS adds its managed project wrapper here.

- Package the canonical viewer with `visualizer/export_viewer.py --revision FULL_COMMIT --destination NEW_DIRECTORY`. The exporter verifies Git-pinned runtime files and preserves entry-owned settings on an explicit refresh. [Distribution guide](../visualizer/RUNTIME_DISTRIBUTION.md)
- Serve the pinned copy with the Hermes entry's read-only `desk_view.py --root DESK --serve --viewer DIRECTORY`. Its numeric-loopback HTTP response supplies the observation settings for that run. [Desk view setup and qualification](../docs/DESK_VIEW.md)
- `make_viewer_bundle.py` builds a fresh Hermes compatibility copy from a working tree, with enabled Hermes settings, its own bundle manifest, credits and scrubbed provenance. Keep entry-level attribution alongside the managed release viewer. [Compatibility bundle and credits](../docs/DESK_VIEW.md#hermes-compatibility-bundle-and-credits)
