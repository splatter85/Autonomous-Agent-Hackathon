# Codex live Viewer: verified stock sample only

The normal Codex setup still hands off to the native Codex project. This optional
read-only Viewer is not part of Start, Stop, role enrollment, or the existing
recorder. It cannot start anything, submit jobs, open shared mail, or sign work
controls. The standalone Viewer simulation remains separate.

## Qualification gate

Use an exact, separately downloaded guided-release ZIP and a fresh dedicated
Codex stock-sample desk. Run the stock receiving email **or** drop sample using
the documented native flow with the owner's permission, not an imported
recording or a different user's desk. An independent operator must verify:

1. The ZIP release receipt and manifest digest, the exact local native project
   and Worker thread rooted at this bundle's `codex/`, and the current monitor
   instance and applied owner Run generation. Positive Run attestation must come
   from native readback and signed-control evidence, not an assumed process PID.
2. This capture belongs to the one stock receiving sample. Verify against the
   seeded fixture, archived capture bytes, and, for email, the dedicated
   loopback Mailpit message. Record the capture digests before creating the
   binding. The isolated sample is item `000001`; any other captured item or
   foreign work order makes the observation unavailable.
3. If enabling Work links, verify the generated order and registered report
   independently. For email, also verify the matching accepted reply. Use
   `codex/tests/judge_sample.py check` on the authorized isolated fixture, not the
   live viewer, to establish the independent completion evidence.

The operator saves their binding **outside** the extracted package and supplies
the binding SHA-256 and the release manifest SHA-256 independently. Don't use
digests computed from unverified local files as proof.

## Binding fields

Use schema `ech.av20.codex-live-binding.v1`. The legacy compatibility
`viewer_commit` is `a85f798ef000934022b64dcfaba782e4e99552e2`; the actual
`runtime_commit` and `work_list_viewer_commit` must **both** equal this guide
release's `sourceCommit`. `release_manifest_sha256` must equal the approved
digest of `contest-release.json`.

- `repo_root` and `desk_root`: exact absolute local paths to this release's
  `codex/` and `codex/.agentware/judge-sample/desk`. No symlinks or junctions.
- `project_id`, `worker_id`, `run_id`, `owner_run_generation`,
  `monitor_instance`: the independently verified native identity. Use a short
  sanitized run label because the Viewer displays it. It is not the epoch.
- `attestor`, `evidence_ref`, `runtime_evidence_ref`: independent evidence
  references. `identity_readback_verified` and `runtime_source_verified` are
  true only after the corresponding checks. Never put credentials or keys here.
- `sample`: exactly `item` (`000001`), `route` (`email` or `drop`) and
  `capture_files` (map of captured relative file names to SHA-256). The email
  map has just `message.eml` (actual archived Mailpit bytes). The drop map has
  `files/001-message.txt` and `files/002-packing-slip.json`.
- `synthetic_work_artifacts` is optional. When supplied, it is a map with only
  item `000001`. Its record has `input_sha256` (the actual `order.md` digest).
  Once the report is independently verified, the record may also have `report`
  (`output/p3-judge-sample-email.json` or `output/p3-judge-sample-drop.json`,
  whichever matches the route) and `report_sha256`.

An input or output added to the binding needs a fresh binding hash and server
restart. Bytes, native identity, and the applied Run still have to match every
time. Editing or removing the current binding revokes the service's access to
observations and Work links until a new binding is independently verified. An
unpinned artifact never becomes a clickable Work link.

## Open from the wizard

Choose **Open verified sample Viewer** in the Codex handoff or enrolled-desk screen. Select the independently verified binding and enter both digests. The wizard uses a free loopback port and opens the read-only view in your browser. Closing the wizard stops this Viewer.

## Run the read-only check

From the extracted bundle, with the two verified hexadecimal pin values:

```powershell
python -B tools/guided_codex_view.py --binding C:\Qualified\codex-binding.json --binding-sha256 BINDING_SHA256 --release-sha256 MANIFEST_SHA256 --check
python -B tools/guided_codex_view.py --binding C:\Qualified\codex-binding.json --binding-sha256 BINDING_SHA256 --release-sha256 MANIFEST_SHA256 --port 28129
```

Open `http://127.0.0.1:28129/prototype/`. Verify the exact Viewer commit, the
feed, and both Work URLs by opening them. Signed owner STOP should show
`stopped.owner` and retain proved links while the same monitor is still
reporting current evidence. After monitor restart or a new signed Run, the old
binding must return 503 for observations and 404 for Work links; repeat the
independent check and rebind. After a verified rebind, reload or reopen the
Viewer. A stale tab never silently trusts a new feed identity. A stale or
shut-down monitor also fails closed.

The historical Splatter bridge and recordings establish provenance for the
implementation only. They are not an authority or acceptance receipt for any
new extraction. Keep live Codex support labeled unqualified until the exact
release passes the independent native run, STOP, and rebind checks above.

## Recovered orders

During the same signed owner Run, the monitor may reoffer a still-unclaimed
order once after it verifies that the original completed turn only inspected
data. A reoffer is not itself evidence of work or completion. The Viewer still
needs the current admitted order, active Worker turn and its matching native submission evidence before
it shows `working`. A stopped, stale or superseded turn does not animate.
Replayed, mismatched, or incomplete receipt evidence never enables Work links.
