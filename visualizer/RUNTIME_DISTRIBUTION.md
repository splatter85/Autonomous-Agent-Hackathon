# Distributing the static viewer

The Autonomous-Agent-Hackathon repository owns the implementation in `visualizer/`. Robot animation, room rendering, camera behavior, input handling and source presentation are maintained there. Each contest entry receives a version-pinned copy when it is packaged. Each entry owns its read-only adapter from native desk events and destination records to the [observation contract](prototype/RUNTIME_INTERFACE.md). The Codex backup records the same ownership in its desk-shift addendum. The Hermes and Codex entries have different native turn, task and receipt sources. [Entry owners and source pins](prototype/evidence/c21/export/entry-adapter-discovery.json)

## Make a release copy

Use a full 40-character commit that includes [the release file list](release-files.txt). From the canonical checkout, run the exporter with a new destination whose parent directory already exists. These examples use PowerShell variables for the commit and destination selected by the packager.

```powershell
python -B visualizer/export_viewer.py --revision $releaseCommit --destination $releaseViewer
```

The destination contains `assets/`, `prototype/` and `viewer-release.json`. The exporter reads file bytes from immutable Git blobs. The manifest records the source commit, exporter version and SHA-256, release-list SHA-256, and each canonical file's Git blob ID, length and SHA-256. The tool fingerprint includes its own committed revision, Git blob and checkout line endings. Export verifies that the running script matches this committed tool, allowing a standard LF or CRLF checkout. The exporter SHA-256 identifies the actual executed script bytes. The viewer payload can come from a different commit. Refresh checks these fields against Git and verifies the manifest's field checksum. The initial C21 candidate's older manifest is recognized through its known historical exporter blob. An identical repeat verifies the existing copy. C21 qualification runs on Windows Splatter. Linux and macOS directory-rename paths have no execution evidence from this qualification. The exporter runs without initializing either contest desk.

At the C21 qualification, the list selects 75 files totaling 13,279,886 bytes before release metadata. Production art accounts for 12,689,287 bytes across 24 files. The other 51 files contain JavaScript, HTML, CSS, configuration and the example used by the viewer's Load Example control. The DJ setup page supports user-selected tracks. The canonical soundtrack configuration ships with an empty track list. Historical screenshots, camera recordings, QA and unused source-art studies stay in the canonical project.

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

## C21 release-copy evidence

On Windows Splatter, corrected exporter `b9de16bd7693204edc5e21b0987bf9bd790027d5` copied all 75 runtime files. Chromium 147.0.7727.15 served every one from that standalone copy and checked its response hash. All four robots, four rooms, four alternate material plates, the saved example and three music groups loaded through the normal static entry points. All 75 payload Git blobs equal the qualified Package D runtime. [Release size and pins](prototype/evidence/c21/export/runtime-size-and-pins.json) · [Corrected manifest](prototype/evidence/c21/export/corrected-release-manifest.json) · [Cold browser run](prototype/evidence/c21/export/corrected-bundle-browser.json)

The Windows boundary suite passed thirteen checks, including a real two-revision refresh, byte-exact configuration preservation, refusal of altered release contents, missing art, concurrent edits during the switch and recovery with an intervening destination. A first-version manifest with a corrupt tool checksum had been accepted by the candidate. The corrected exporter rejects that corruption in both old and new manifests, including a new manifest with a recomputed field checksum. [Candidate reproduction](prototype/evidence/c21/export/metadata-before-repair.json) · [Corrected checks](prototype/evidence/c21/export/corrected-boundary-checks.json)


## Supplied Hermes adapter and legacy bundle assembly

The later Hermes entry supplies [desk_view.py](../tools/desk_view.py) and [launch documentation](../docs/DESK_VIEW.md). Use this guide's immutable export as the canonical runtime release path, then pass its directory to `desk_view.py --serve --viewer`. The adapter overlays its entry-specific observation configuration in HTTP responses; it does not change the disabled file or manifest on disk. Its [actual stable-desk source-to-screen and poll-recovery check](prototype/work-notes/c21-adapter-qualification.md) passed. Full AV16 source coverage, consistent-cut and restart-history qualification remains open.

The retained `tools/make_viewer_bundle.py` is a separate fresh-only Hermes compatibility assembly from the selected working tree. At C21 its scanner selected the same 75 runtime files, and its credits/provenance and rights notes remain useful. It emits a different manifest and Hermes settings, has no verified refresh, and is not the canonical commit-pinned runtime release path. Keep release-level attribution and rights material outside the managed viewer directory. Do not refresh a directory produced by one tool with the other. This distinction preserves existing upstream callers without creating another maintained viewer source.

## AV20 / Package E pinned release

Runtime a85f798ef000934022b64dcfaba782e4e99552e2 exports 79 payload files totaling 13,361,575 bytes. The four receiving modules and integration add 81,689 bytes over the C21/pickup payload; the 24 image assets are unchanged. Source, tests, QA and evidence remain canonical; only allowlisted runtime bytes enter an entry copy.

The final Windows standalone check verified every exported Git object, byte count and SHA-256, loaded the actual courier-to-feeder sequence from a cold copy, and passed twelve boundary tests including pickup-to-final refresh and exact entry configuration preservation. [Qualification](prototype/evidence/polish-e/qualification/README.md#standalone-release-and-reproduction) · [Original art/sound provenance](prototype/work-notes/polish-e-provenance.md) · [Entry handoff and publication](prototype/evidence/polish-e/delivery.md).

Each entry receives a separate copy pinned to that same canonical runtime. Neither adapter nor live desk is changed by staging the copy. Old snapshot-only publications remain valid and visually neutral. The optional captured receipt occurrence requires the separately coordinated [Package E source contract](prototype/RUNTIME_INTERFACE.md#av20--package-e-optional-original-capture-evidence); full AV16 remains open.


## Package H isolated distribution

Package H uses the same explicit runtime export allowlist and immutable standalone procedure. [H delivery](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/visualizer/prototype/evidence/polish-h/delivery-final.md) records the final exact Git source, new release directory, manifest, resolved dependency closure and new Splatter preview. [H quality report](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/visualizer/prototype/work-notes/polish-h-closeout.md) distinguishes the broad first-candidate capture and performance receipts from the final affected reruns. Earlier A-G release roots and preview listeners are preserved. No live contest desk is refreshed by this isolated package.

## Package I Phase 1 isolated distribution

Runtime `948195764233bf4d30d7c94d2b80d145c1bb07e8` adds exactly three allowlisted modules: `worker-groove.mjs`, `music-performance.mjs` and `performance-beat-grid.mjs`. The export has 101 files / 13,640,772 bytes, 133 closed static dependency edges and unchanged disabled-source defaults. Its standalone root is `C:\Users\splat\agent-visualizer-releases\package-i-9481957`, served on numeric loopback 58025. Earlier candidate, H and other immutable release roots remain unchanged.

[Phase 1 delivery](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/docs/campaigns/AGENT-VISUALIZER-POLISH-I/DELIVERY.md) links exact Git/manifest/HTTP byte verification, cold starts, quartet and real nib-contact captures, native records and publication. Studio uses a labelled synthetic clock. Actual playback uses user-selected browser-local Boy Band or K-Pop music with measured rhythmic support; no commercial tracks are bundled. This separate release does not refresh a live contest entry.


## Package I Phase 2 isolated distribution

Qualified runtime `b021dd4961e4768822f4d1619549cc0f617c0629` adds `performance-variations.mjs` and `performance-effects.mjs` to the explicit allowlist. The fresh canonical export contains **103 files / 13,676,259 bytes**, with **137 closed static dependency edges**. Its manifest SHA-256 is `7054aab2c576890b1e229e52ef87fd12c45635cb087f24910569ddedf987cfc3`.

The separate immutable root is `C:\Users\splat\agent-visualizer-releases\package-i-phase2-b021dd4`, served on [numeric loopback 58026](http://127.0.0.1:58026/prototype/); [Studio](http://127.0.0.1:58026/prototype/test-studio.html) uses the same export. All 103 payloads match raw Git blobs, manifest lengths/digests, disk and actual HTTP responses. Independent cold probes check 89 distinct fetched resources and public Bell/solo/Stop behavior. The ordinary default is Demonstration with source disabled and no owner music bundled.

[Phase 2 delivery](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/docs/campaigns/AGENT-VISUALIZER-POLISH-I/PHASE2-DELIVERY.md) links exact preservation, cold readbacks and source pins. Twelve prior immutable copies / 1,117 payloads and previous numeric-loopback preview roots are unchanged, including the separate Phase 1 port 58025. Native records and later evidence/NAV/RAM commits retain the qualified runtime pin. Neither live contest desk is refreshed.

## Combined H controls and Package I Phase 2 source

The combined source uses the H controls branch and the Package I Phase 2 runtime. Its export allowlist includes the H animation scrubber, timeline and observed-paper module alongside the five Package I performance modules. The upstream Package I Phase 2 hashes, payload count and port above identify the separate release. Export and verify the combined source from its own commit.

## Normal local viewer entrypoints

Export each qualified candidate to a fresh direct child of the shared release directory. Promote a verified export in one operation. The previous release stays available for rollback and for any page still using it.

```powershell
python -B tools/viewer_current.py --releases $releaseRoot promote --release $releaseName --commit $releaseCommit
python -B tools/viewer_current.py --releases $releaseRoot show
python -B tools/viewer_current.py --releases $releaseRoot serve --port $previewPort
```

Standalone previews, the normal Hermes launcher and the normal Codex observation bridge can use that same release root. Pass `--viewer-current` to the native desk adapter or launcher, with its existing desk settings and port. Keep fixed `--viewer` bindings for archived and judged runs. Desk servers still supply their own observation settings and any already-authorized controls. Standalone previews open in Demonstration mode. The installed shared-library helper can supply one private music library to these origins without placing any audio in the release.

The normal `/prototype/` and Studio addresses stay stable. A page opened or refreshed after promotion uses the new release. Its relative modules and assets retain the selected release for the life of the page, so a promotion during load cannot split the module graph. Refresh existing pages to pick up the new runtime. Leave older exports in their original folders so already-open pages can finish loading.
