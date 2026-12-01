"""Read-only Viewer for one independently attested stock Codex judge sample.

Nothing here creates an enrollment, signs a control, starts a harness, or
reads shared mail. The binding must be produced by an independent operator.
"""
from __future__ import annotations

import argparse
import hashlib
from http.server import ThreadingHTTPServer
import json
import math
from pathlib import Path
import re
import time

import codex_av20_bridge as base
from codex_desk_live import REPORT, branded_handler, make_bridge, sealed_viewer


_MINIMUM = {
    "codex/tools/judge_setup.py", "codex/tests/judge_sample.py", "codex/ethos/codex.py",
    "codex/ethos/runtime.py", "codex/ethos/monitor.py", "codex/ethos/state.py",
    "codex/ethos/native.py", "codex/ethos/inbox.py", "codex/ethos/owner.py",
    "tools/guided_codex_view.py", "tools/codex_av20_bridge.py", "tools/codex_desk_live.py",
    "tools/viewer_current.py", "tools/desk.ico", "visualizer/viewer-release.json",
}
_NAME = re.compile(r"(?:[A-Za-z0-9._ -]+/)*[A-Za-z0-9._ -]+\Z")
_NUMERIC_ITEM = re.compile(r"[0-9]+\Z")
_CHECKED_TOOLS = frozenset(name for name in _MINIMUM if name.startswith("tools/"))
_SAMPLE = "000001"
_MAX_BINDING = 24_000
_CAPTURE_FILES = {"email": {"message.eml"}, "drop": {"files/001-message.txt", "files/002-packing-slip.json"}}


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _is_digest(value):
    return isinstance(value, str) and base.HASH.fullmatch(value) is not None


def _pinned_object(path, digest, limit=base.LIMIT):
    if not _is_digest(digest):
        raise base.Hold("an independent SHA-256 pin is required")
    raw = base.read_bytes(path, limit)
    if _digest(raw) != digest:
        raise base.Hold("pinned proof or manifest changed")
    value = json.loads(raw, object_pairs_hook=base.unique_object)
    if not isinstance(value, dict):
        raise base.Hold("expected a pinned object")
    return value


class ReleasePin:
    """Compare the extracted runtime with the release manifest, not local Git state."""

    def __init__(self, bundle: Path, digest: str):
        self.bundle = base.ordinary(bundle)
        self.repo = base.ordinary(self.bundle / "codex")
        self.path = self.bundle / "contest-release.json"
        self.digest = digest
        manifest = _pinned_object(self.path, digest)
        files = manifest.get("files")
        commit = manifest.get("sourceCommit")
        view_digest = manifest.get("viewerManifestSha256")
        if (manifest.get("profile") != "agentdesk.contest-release.v1"
                or manifest.get("distribution") != "post-submission-guided"
                or not isinstance(commit, str) or not base.COMMIT.fullmatch(commit)
                or not _is_digest(view_digest) or not isinstance(files, dict)
                or not _MINIMUM.issubset(files) or len(files) > base.PACKAGE_ENTRY_LIMIT
                or not isinstance(files["visualizer/viewer-release.json"], dict)
                or files["visualizer/viewer-release.json"].get("sha256") != view_digest):
            raise base.Hold("not the guided Codex/Viewer release")
        self.commit = commit
        self.files = {}
        total = 0
        for name, row in files.items():
            if not name.startswith("codex/") and name not in _CHECKED_TOOLS:
                continue
            parts = name.split("/")
            if (not _NAME.fullmatch(name) or any(part in (".", "..") or part.rstrip(". ") != part for part in parts)
                    or not isinstance(row, dict) or row.get("sourcePath") != name
                    or type(row.get("bytes")) is not int or not 0 <= row["bytes"] <= base.PACKAGE_BYTES_LIMIT
                    or not _is_digest(row.get("sha256"))):
                raise base.Hold("invalid extracted runtime manifest entry")
            total += row["bytes"]
            if total > base.PACKAGE_BYTES_LIMIT:
                raise base.Hold("runtime release exceeds verification limit")
            self.files[name.casefold()] = (parts, row["bytes"], row["sha256"])
        expected = sum(name.startswith("codex/") or name in _CHECKED_TOOLS for name in files)
        if len(self.files) != expected:
            raise base.Hold("case-ambiguous runtime paths")

    def __call__(self, repo: Path, commit: str) -> bool:
        if repo != self.repo or commit != self.commit or _digest(base.read_bytes(self.path)) != self.digest:
            return False
        for parts, size, digest in self.files.values():
            raw = base.read_bytes(self.bundle.joinpath(*parts), size)
            if len(raw) != size or _digest(raw) != digest:
                return False
        # Do not attribute execution to the release if an unpinned file can
        # shadow a module. The dedicated runtime itself is checked separately.
        count = 0
        todo = [(self.repo, ())]
        while todo:
            folder, prefix = todo.pop()
            for path in folder.iterdir():
                count += 1
                if count > base.PACKAGE_ENTRY_LIMIT:
                    return False
                if not prefix and path.name == ".agentware":
                    continue
                path = base.ordinary(path)
                path_parts = (*prefix, path.name)
                if path.is_dir():
                    todo.append((path, path_parts))
                elif "/".join(("codex", *path_parts)).casefold() not in self.files:
                    return False
        return True


def _sample_spec(binding):
    sample = binding.get("sample")
    if (not isinstance(sample, dict) or set(sample) != {"item", "route", "capture_files"}
            or sample["item"] != _SAMPLE or not isinstance(sample["route"], str)
            or sample["route"] not in _CAPTURE_FILES
            or not isinstance(sample["capture_files"], dict)
            or set(sample["capture_files"]) != _CAPTURE_FILES[sample["route"]]
            or not all(_is_digest(v) for v in sample["capture_files"].values())):
        raise base.Hold("an independently pinned stock sample capture is required")
    report = f"output/p3-judge-sample-{sample['route']}.json"
    work = binding.get("synthetic_work_artifacts")
    if work is not None:
        if (set(base.work_manifest(work)) != {_SAMPLE}
                or work[_SAMPLE].get("report", report) != report):
            raise base.Hold("only the pinned stock order and its expected report are eligible")
    return sample, report


class GuidedBridge(make_bridge(base)):
    """The historical bridge plus exact guided-release and stock-capture gates."""

    def __init__(self, *args, sample, report, binding_pin, **kwargs):
        self.sample = sample
        self.stock_report = report
        self.binding_file, self.binding_digest = binding_pin
        super().__init__(*args, **kwargs)

    def binding_matches(self):
        if (_digest(base.read_bytes(self.binding_file, _MAX_BINDING)) != self.binding_digest
                or not super().binding_matches()):
            return False
        monitor, _ = base.read_object(self.desk / "monitor-status.json")
        stamp = monitor.get("at")
        worker = monitor.get("roles")
        worker = worker.get("worker") if isinstance(worker, dict) else None
        return (monitor.get("monitor_instance") == self.monitor_instance
                and monitor.get("phase") == "running"
                and monitor.get("explicit_run_required") is False and monitor.get("problem") is None
                and isinstance(worker, dict) and worker.get("thread_id") == self.worker
                and type(stamp) in (float, int) and math.isfinite(stamp)
                and 0 <= time.time() - stamp < base.MONITOR_FRESH_MS / 1000)

    def _capture(self):
        found = None
        for folder in ("inbox", "originals", "no-work"):
            directory = base.ordinary(self.desk / folder)
            for path in directory.iterdir():
                if not _NUMERIC_ITEM.fullmatch(path.name):
                    continue
                if path.name != _SAMPLE:
                    raise base.Hold("non-stock item in the isolated sample desk")
                data, _ = base.read_object(path / "metadata.json")
                stamp = base.recorded_utc(data.get("received_utc"))
                if not stamp or data.get("number", _SAMPLE) != _SAMPLE:
                    raise base.Hold("stock capture receipt is unavailable")
                email = self.sample["route"] == "email"
                identity = data.get("message_id") if email else None
                who = data.get("from_address")
                if email:
                    key = data.get("source_key")
                    if (data.get("source") != "mailpit" or identity != "<p3-judge-sample@agentware.test>"
                            or who != "p3-supplier@agentware.test" or data.get("recipient") != "receiving@agentware.test"
                            or not isinstance(key, str) or not re.fullmatch(r"mailpit:[A-Za-z0-9._-]{1,128}", key)):
                        raise base.Hold("email is not the preset stock sample")
                elif data.get("source") != "desk-drop" or data.get("source_key") != "desk-drop:judge-receiving-sample":
                    raise base.Hold("drop is not the preset stock sample")
                for name, digest in self.sample["capture_files"].items():
                    if _digest(base.read_bytes(path.joinpath(*name.split("/")), base.MAX_ARTIFACT)) != digest:
                        raise base.Hold("stock sample capture changed")
                if found is not None:
                    raise base.Hold("ambiguous stock capture")
                found = ({"source": data["source"], "receivedAt": stamp}, identity)
        return found

    def read_captures(self):
        capture = self._capture()
        if self.captures and self.captures.get(_SAMPLE) != capture:
            raise base.Hold("stock capture disappeared or changed")
        return {_SAMPLE: capture} if capture is not None else {}

    def current_source(self):
        state, raw = super().current_source()
        # These are the native runtime's applied signed-control receipts, not
        # merely a moving generation counter. The independent binding attests
        # how the receipts were verified; this publisher never handles the key.
        owner = state["owner_events"]
        run = state["run"]
        active = [event for event in owner if isinstance(event, dict) and event.get("action") == "run"
                  and event.get("revision") == self.epoch]
        def applied(event):
            ident, previous, revision = (event.get(key) for key in
                                          ("command_id", "based_on_owner_revision", "revision"))
            return (isinstance(ident, str) and base.IDENT.fullmatch(ident)
                    and type(previous) is int and type(revision) is int
                    and 0 <= previous < revision <= state["revision"])
        if (len(active) != 1 or not applied(active[0]) or not isinstance(owner[-1], dict)
                or (run["owner_stop"] and (
                    owner[-1].get("action") != "stop" or not applied(owner[-1])
                    or owner[-1]["revision"] <= self.epoch or run["on"] is not False
                    or run.get("intake_on") is not False))
                or (not run["owner_stop"] and owner[-1] != active[0])):
            raise base.Hold("current applied owner Run or STOP receipt is not available")
        tasks = ([state["task"]] if state.get("task") is not None else []) + state["closed"]
        for task in tasks:
            if not isinstance(task, dict) or task.get("order_id") not in (None, _SAMPLE):
                raise base.Hold("non-stock objective cannot be presented")
        for path in base.ordinary(self.desk / "work-orders").iterdir():
            if _NUMERIC_ITEM.fullmatch(path.name) and path.name != _SAMPLE:
                raise base.Hold("non-stock work order in the isolated sample desk")
        if any(task.get("order_id") == _SAMPLE for task in tasks) and self._capture() is None:
            raise base.Hold("cannot bind an objective to an unwitnessed stock capture")
        return state, raw

    def completed(self, item, task, lines, capture):
        references = set(REPORT.findall("\n".join(lines or ())))
        return references == {self.stock_report} and super().completed(item, task, lines, capture)

    def work_record(self, item, entry, closed):
        capture = self._capture()
        if item != _SAMPLE or capture is None:
            return None, {}
        row, artifacts = super().work_record(item, entry, closed)
        if row and row["complete"]:
            task = next(task for task in closed if task.get("order_id") == item and task.get("state") == "closed")
            if not self.completed(item, task, self.read_order(item), capture):
                raise base.Hold("closed stock work lacks matching completion evidence")
        return row, artifacts


def open_bridge(bundle: Path, binding_path: Path, binding_sha256: str, release_sha256: str):
    pin = ReleasePin(bundle, release_sha256)
    binding_path = base.ordinary(binding_path)
    if pin.bundle in binding_path.parents:
        raise base.Hold("the independent binding must be outside the extracted release")
    binding = _pinned_object(binding_path, binding_sha256, _MAX_BINDING)
    sample, report = _sample_spec(binding)
    desk = base.ordinary(pin.repo / ".agentware" / "judge-sample" / "desk")
    if (binding.get("release_manifest_sha256") != release_sha256
            or not isinstance(binding.get("monitor_instance"), str)
            or not base.IDENT.fullmatch(binding["monitor_instance"])
            or binding.get("work_list_viewer_commit") != pin.commit
            or not all(isinstance(binding.get(field), str) for field in ("repo_root", "desk_root"))
            or base.ordinary(Path(binding["repo_root"])) != pin.repo
            or base.ordinary(Path(binding["desk_root"])) != desk):
        raise base.Hold("binding does not belong to this exact released Codex desk and Viewer")
    latest = sealed_viewer(base, pin.bundle, release_sha256)
    bridge = GuidedBridge(binding_path, binding_sha256, pin.commit, pin.bundle / "visualizer",
                          latest=latest, source_verifier=pin, sample=sample, report=report,
                          binding_pin=(binding_path, binding_sha256))
    bridge.current_source()  # Fail before opening a socket on stale/unverified state.
    return bridge


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binding", required=True, type=Path, help="independently attested absolute JSON path")
    parser.add_argument("--binding-sha256", required=True, help="independent SHA-256 of that binding")
    parser.add_argument("--release-sha256", required=True, help="independent SHA-256 of contest-release.json")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--port", type=int, help="explicit loopback port; no work controls")
    mode.add_argument("--check", action="store_true", help="validate evidence without serving or changing it")
    args = parser.parse_args()
    if args.port is not None and not 0 <= args.port <= 65535:
        parser.error("choose a valid local port")
    bundle = Path(__file__).absolute().parents[1]
    try:
        bridge = open_bridge(bundle, args.binding, args.binding_sha256, args.release_sha256)
        if args.check:
            bridge.publication()
            print("Binding, release, and current stock-sample evidence verified. Nothing started.")
            return 0
        with ThreadingHTTPServer(("127.0.0.1", args.port), branded_handler(base, bridge, bundle)) as server:
            url = f"http://127.0.0.1:{server.server_port}/prototype/"
            print(f"Read-only stock Codex Viewer: {url}", flush=True)
            server.serve_forever()
    except (OSError, ValueError, TypeError, KeyError):
        parser.exit(2, "Could not verify the exact release, stock sample, or current signed monitor binding. No work started.\n")


if __name__ == "__main__":
    raise SystemExit(main())
