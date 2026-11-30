# Judge package notes: minimal verification (proposal)

Status: proposal only. No code was changed. `Setup.cmd --verify` stays the full developer-checkout check.

## Why `--verify` does not fit a minimal judge package

`setup/bootstrap.py` runs two suites from the repository root:

- `python -B -m unittest discover -s runtime/ethos/tests`
- `python -B -m unittest discover -s runtime/operator -p "test_*.py"`

Some modules in them need material a minimal package leaves out.

| Module | Needs |
| --- | --- |
| `runtime/ethos/tests/test_ech8_runner.py` | `docs/campaigns/ETHOS-CONVERGENCE-HARDENING/ech8/ech8_run.py`, `ech5/ech5_eval.py` and `ech5/fixtures/` (private runner, evaluator and fixtures). It fails at import. |
| `runtime/operator/test_desk_view.py` | `visualizer/` (builds a viewer bundle from it, serves `prototype/*.mjs`) and `runtime/operator/desk_view_reader_check.mjs`, which runs under `node` (that part is skipped when node is absent, but the module still imports `tools/make_viewer_bundle.py` and reads `visualizer/`). |

No other test module imports `docs/campaigns/**` or `visualizer/**`. The remaining modules need only files a judge package already carries: `runtime/`, `setup/` (prompt files, `enroll.py`, `bootstrap.py`, `role-bindings.example.json`), `tools/`, `checks/operator/`, `tests/fixtures/calendar/` and `runtime/ethos/tests/fixtures/senders/`.

## Proposed minimal judge verification

Two commands from the `hermes\` folder, each in its own process, with `TMPDIR` outside the checkout:

```
python -B -m unittest discover -s runtime/ethos/tests -p "test_[!e]*.py"
python -B -m unittest discover -s runtime/operator -p "test_[!d]*.py"
```

The patterns drop exactly one module each: `test_ech8_runner.py` (the only `test_e*`) and `test_desk_view.py` (the only `test_d*`). A discovery-only count at b387b78 (nothing run) found 363 and 183 tests, against 406 and 206 in the full suites; the 43 and 23 left out are the two excluded modules.

If the package prefers an explicit list over a pattern, run these modules (each as `python -B -m unittest <module>` from the folder holding it, or by the same `discover -p` with one name):

- `runtime/ethos/tests`: `test_bootstrap_mail`, `test_inbox`, `test_intake_scope`, `test_judge_setup`, `test_judge_start`, `test_monitor`, `test_monitor_policy`, `test_objectives`, `test_owner_controls`, `test_peer_send`, `test_review_fixes`, `test_role_notes`, `test_role_scope`, `test_run_timer`.
- `runtime/operator`: `test_calendar`, `test_operator_source`, `test_receiving`, `test_receiving_core`, `test_run_report`, `test_shown_path`.

Caveats for whoever packages this:

- The patterns are written against today's file names. A new `test_e*` or `test_d*` module would be skipped silently, so the list form is safer if modules are added.
- `test_calendar` needs `tests/fixtures/calendar/`, `test_receiving` needs `checks/operator/quote-case/`, and `test_judge_start` and `test_judge_setup` need the `setup/` files. Keep those in the package.
- Optionally label the command in the README as "judge package check" next to the full-checkout `--verify`; that wording is not added here.
