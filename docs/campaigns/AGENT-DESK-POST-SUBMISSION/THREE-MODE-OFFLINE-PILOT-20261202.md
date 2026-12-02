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
