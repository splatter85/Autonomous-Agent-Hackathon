# Distributing the static viewer

The Autonomous-Agent-Hackathon repository owns the implementation in `visualizer/`. Robot animation, room rendering, camera behavior, input handling and source presentation are maintained there. Each contest entry receives a version-pinned copy when it is packaged. Each entry owns its read-only adapter from native desk events and destination records to the [observation contract](prototype/RUNTIME_INTERFACE.md). The Codex backup records the same ownership in its desk-shift addendum.

## Make a release copy

Use a full 40-character commit that includes [the release file list](release-files.txt). From the canonical checkout, run the exporter with a new destination whose parent directory already exists. These examples use PowerShell variables for the commit and destination selected by the packager.

```powershell
python -B visualizer/export_viewer.py --revision $releaseCommit --destination $releaseViewer
```

The destination contains `assets/`, `prototype/` and `viewer-release.json`. The exporter reads file bytes from immutable Git blobs. The manifest records the source commit, exporter version and SHA-256, release-list SHA-256, and each canonical file's Git blob ID, length and SHA-256. The exporter SHA-256 identifies the actual executed script bytes. The source commit and Git blob IDs independently identify the canonical payload. An identical repeat verifies the existing copy. C21 qualification runs on Windows Splatter. Linux and macOS directory-rename paths have no execution evidence from this qualification. The exporter runs without initializing either contest desk.

At the C21 qualification, the list selects 75 files totaling 13,279,886 bytes before release metadata. Production art accounts for 12,689,287 bytes across 24 files. The other 51 files contain JavaScript, HTML, CSS, configuration and the example used by the viewer's Load Example control. The DJ setup page supports user-selected tracks. The canonical soundtrack configuration ships with an empty track list. Historical screenshots, camera recordings, QA and source-art studies stay in the canonical project.

Serve the copied directory on numeric loopback; open `/prototype/`. ES modules require HTTP. Packagers can serve it using their existing static server, or preview it locally with the following command.

```powershell
python -m http.server 8000 --bind 127.0.0.1 --directory $releaseViewer
```

## Refresh a recognized copy

```powershell
python -B visualizer/export_viewer.py --revision $nextCommit --destination $releaseViewer --refresh
```

The exporter checks the previous manifest against its original commit, checks all managed file contents, and refuses unexpected files, directories and links. The sole entry-owned exception is `prototype/observation-source.json`. Fresh copies receive the disabled template. Refresh preserves the exact bytes of the entry's existing observation configuration. The manifest continues to describe the canonical template. Keep the adapter's program, publication data, private records and any other entry-owned files outside the managed viewer directory. The entry's server can serve its authorized fixed publication path on the same numeric-loopback origin. [Maintained publication reader](prototype/RUNTIME_INTERFACE.md#c16-maintained-publication-reader)

Stage release copies away from a running deployment. The exporter verifies the complete staged directory before switching it into place. Refresh retains the preceding copy as a uniquely named sibling, rechecks it before and after the switch, and prints its location. The old commit must still be available to Git. If a different writer changes a release during the switch, the exporter attempts to restore the prior directory without replacing any intervening destination. An error identifies retained copies for inspection. A packager can select a new destination whenever an existing directory contains unrelated files or edits.

## Qualify a new entry

The adapter owner supplies an opaque scope, an inclusive source watermark, the evidence and original times for each supported facet, and a consistent read boundary for any facts combined in one publication. A maintained source also needs producer-issued generation and expiry, restart rules and independent destination checks. Reuse the same viewer against each qualified entry. The C21 Hermes artifact records independent historical destination checks. The separate Codex backup records its Prompt 4 destination grades. An enabled maintained publisher and fresh source-to-screen qualification remain entry-specific. [C21 ETHOS qualification](prototype/work-notes/c21-ethos-qualification.md)

When adding a runtime dependency, review its distribution rights and update the release list in the same canonical commit. Rerun the release-copy checks against that commit and exercise the affected feature from the exported directory. Public release and artwork acceptance follow the entry's existing owner decisions.
