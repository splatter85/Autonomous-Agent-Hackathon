# Two offline modes and Codex fixture pass: 2 December 2026

**Conclusion:** The Sim and Studio entry points in Splatter's installed package can serve their verified content without a login or real desk. The model-free Codex tests pass. This was **not** a new VM installation, a visual test of the real GUI, or a native Codex work order.

## Pin and containment

- Native source and test receipt base: `post-submission/guided-installer` at `8ace14a`. This is a documentation/receipt commit after tested release `33eb52a5c00595d825e34adec61ead4b6a3dfc74`; the tests and their runtime were not changed between these two revisions.
- Independently rehashed the previously qualified 174,001,219-byte ZIP retained on Splatter: `c36ed260c2c3734c295cb346e91537664cee9875802e569de557ee0309f323d5`. Read the manifest from those archive bytes; its SHA-256 is `e849ec27e6ffd13756b2102cd45cfe8b2e665d3682ef230fc41ba21b2d28c025`. It matches the installed manifest.
- `audit_local_desk_shortcuts.ps1` on the actual Windows Desktop verified the Real Desk, Stop, Sim and Studio shortcut targets and installed release pins. This read shortcut metadata only; no live shortcuts were launched.
- `check_offline_desk_modes.py` verified hashes and lengths of all listed installed payload files, then ran each installed standalone launcher separately, with `--no-open`, on private loopback. Each child was terminated and waited out before moving on. No VM, installed software, authentication, active desk, Windows trust, or user settings changed.

## Observed results

| Mode | Page served | HTTP | Response bytes |
|---|---|---:|---:|
| Sim | `/prototype/index.html?sim=1` | 200 | 30,982 |
| Studio | `/prototype/test-studio.html` | 200 | 15,626 |

The first loopback request in the restricted runner failed with Windows socket error 10013. The explicitly scoped loopback check then succeeded; no firewall or Windows policy setting was changed. The HTTP probe does not claim that browser windows actually opened or every animation passed.

| Codex fixture suite | Passed | Boundary |
|---|---:|---|
| `runtime/ethos/tests/test_guided_codex.py` | 30 | Model-free wizard, prepared vs enrolled, permission/reopen and mailbox handling. Fake identities confined to a disposable fixture. |
| `tools/test_guided_codex_view_acceptance.py` | 15 | Sealed and stale Viewer releases/bindings, report/reply linkage and Stop semantics using synthetic receipts. No fresh report or provider turn. |

[Verbose test output](THREE-MODE-FIXTURES-20261202.txt)

## Repeat the smallest no-login check

From this pilot checkout, use a **known, trusted local package** and the release manifest digest independently read from the qualified ZIP (do not accept a hash supplied by an unknown installed package). The following is an example for the Splatter 33eb52a release:

```powershell
python -I -B tools/check_offline_desk_modes.py "$env:LOCALAPPDATA/Agentware/AgentDesk/Current" --manifest-sha256 e849ec27e6ffd13756b2102cd45cfe8b2e665d3682ef230fc41ba21b2d28c025
```

For an actual clean-VM walkthrough and real Codex acceptance criteria, see the [three-mode contract](THREE-MODE-LAUNCHER.md). Do not reuse another computer's credentials, fabricate an enrollment, or treat a fixture report as a native one.

## New private three-mode candidate, after the installed baseline

Build `369d6ae575fe968fa8bc7863c0f7c7c15d6063ee` includes the new chooser and qualified native reattachment gates. This was **not** installed on Splatter or the VM. No public release or active shortcut was changed.

| Private artifact | Source + bytes | Purpose |
|---|---|---|
| Agent-Desk-ThreeMode-Native-369d6ae57.zip | 448 entries; 174,074,837 bytes; SHA-256 `4fa34960c3b66c4955842eb2bcfa245b5101287ea2db5b337c347f21c31326e8` | Intended private VM candidate. Existing first-window native bootstrap; unsigned, no bundled Python. |
| Agent-Desk-ThreeMode-369d6ae57.zip | 447 entries; 174,006,786 bytes; SHA-256 `8869dc0e2ed262d15bc793764efbd9b39a2df056c63cfcb3a5c6171a66223643` | Same source, reference packaging check without the optional native bootstrap. Not a separate product or release. |

- The release builders verified both archives. The native-preview archive was independently rehashed, then extracted into a disposable folder. Its manifest SHA is `31f43efc85a7015e4d381cf921331b0b8a8537619f1491b12281f33892bc0fb2`; its Viewer manifest SHA is `390d6c1d2ab5f903a1565b8b8efbf902fcfc2be8a7dbaf744dc08b8661ebb2d6`.
- The actual **packaged** Tk chooser constructed the four top-level buttons: Real Desk, Sim, Studio, Manage desks. Invoking the two offline buttons dispatched the expected real packaged paths/arguments under a process-launch spy. A separate direct no-open smoke from the same extracted files launched the **real** two loopback servers sequentially. Sim returned 200 and 30,982 bytes; Studio returned 200 and 15,626 bytes; both closed. No visible Windows or real ML model job was exercised.
- On the source candidate, 7 three-mode route tests, 12 guided setup tests, 2 focused qualified recovery tests and 4 installer-recovery tests passed. The original offline Codex wizard and Viewer qualification results are above. Wrong release pin refused execution. An extra broader `test_judge_launcher.py` invocation did not produce a completion receipt and was stopped; do not report a full integration-suite pass.
- Remaining: clean VM under actual Windows security policy; visually inspect the first-click wizard and menu; test four-role Codex reattachment with legitimately granted scope; prove one real local report, one same-thread reply, signed Stop and relaunch; qualify Hermes and the clean/upgrade matrix. Nothing here establishes native Codex end-to-end acceptance or public installer readiness.
