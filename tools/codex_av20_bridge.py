"""Read-only Codex objective snapshots for the AV20 viewer.

An independently qualified source binding is required. No action, result or
transport is inferred from the objective snapshot.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import threading
import time
from urllib.parse import urlsplit

from viewer_current import CurrentViewer, music_overlay
from uuid import uuid4


VIEWER = "a85f798ef000934022b64dcfaba782e4e99552e2"
RELEASE_MANIFEST_SHA256 = "db5599394352062ab07d655da50ea8441196189f1a50059a048c6a53b4e6957c"
PROFILE = "agent-visualizer.observation-publication.v1"
PRODUCER = "codex-objectives"
LIMIT = 4_000_000
MAX_SEQ = (1 << 53) - 1
IDENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
ITEM = re.compile(r"[0-9]{1,128}\Z")
HASH = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
UTC = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|\+00:00)", re.ASCII)
REPORT = re.compile(r"output/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-][A-Za-z0-9_. -]*\.(?:json|md|txt|csv)")
ARTIFACT = re.compile(r"/work-artifacts/([0-9]{1,128})/(input|output)")
MAX_ARTIFACT = 1_000_000
PUBLICATION_LIFETIME_MS = 60_000
MONITOR_FRESH_MS = 8_000
PACKAGE_ENTRY_LIMIT = 4096
PACKAGE_BYTES_LIMIT = 80_000_000
REQUIRED_CODEX_FILES = {"README.md", "Setup.cmd", ".env.example", "tools/judge_setup.py",
                        "tools/codex_av20_bridge.py", "ethos/__init__.py", "tests/judge_sample.py",
                        "tests/receiving_skills_rehearsal.py"}


class Hold(ValueError):
    """The publisher cannot establish a current source observation."""


def ordinary(path: Path) -> Path:
    if not path.is_absolute():
        raise Hold("absolute paths are required")
    for part in reversed((path, *path.parents)):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise Hold("redirected paths are not supported")
    return path.resolve(strict=True)


def read_bytes(path: Path, limit: int = LIMIT) -> bytes:
    ordinary(path)
    with path.open("rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise Hold("not a regular file")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise Hold("source exceeds limit")
    return data


def read_object(path: Path) -> tuple[dict, bytes]:
    raw = read_bytes(path)
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise Hold("expected an object")
    return value, raw


def repo_is_pinned(repo: Path, candidate: str) -> bool:
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_TERMINAL_PROMPT": "0"}
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True,
                          text=True, timeout=4, env=env, check=True).stdout.strip()
    root = subprocess.run(["git", "-C", str(repo), "rev-parse", "--show-toplevel"], capture_output=True,
                          text=True, timeout=4, env=env, check=True).stdout.strip()
    clean = subprocess.run(["git", "-C", str(repo), "diff", "--quiet", "HEAD", "--"],
                           capture_output=True, timeout=4, env=env)
    return (head == candidate and clean.returncode == 0 and
            os.path.normcase(os.path.abspath(root)) == os.path.normcase(os.path.abspath(repo)))


def git_bytes(repo: Path, *args: str, stdin: bytes | None = None) -> bytes:
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_REPLACE_OBJECTS": "1",
           "GIT_LITERAL_PATHSPECS": "1", "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.run(["git", "-C", str(repo), *args], input=stdin, capture_output=True,
                          timeout=45, env=env, check=True).stdout


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Hold("duplicate manifest key")
        result[key] = value
    return result


def package_is_clean(root: Path, package_commit: str) -> bool:
    return (repo_is_pinned(root, package_commit) and
            not git_bytes(root, "status", "--porcelain=v1", "--untracked-files=all"))


def verify_package(repo: Path, candidate: str, package_commit: str, manifest_sha256: str) -> Path:
    """Verify the selected nested Git tree against the independently pinned manifest once."""
    if repo.name != "codex":
        raise Hold("nested entry must be package-root/codex")
    root = ordinary(repo.parent)
    if not package_is_clean(root, package_commit):
        raise Hold("package checkout is not clean at its exact commit")
    if ordinary(Path(__file__).absolute()) != ordinary(repo / "tools" / "codex_av20_bridge.py"):
        raise Hold("bridge must run from the selected nested entry")
    manifest_raw = read_bytes(root / "PACKAGE_MANIFEST.json")
    if hashlib.sha256(manifest_raw).hexdigest() != manifest_sha256:
        raise Hold("package manifest pin differs")
    manifest = json.loads(manifest_raw, object_pairs_hook=unique_object)
    if (not isinstance(manifest, dict) or set(manifest) != {"version", "sources", "files"}
            or type(manifest.get("version")) is not int or manifest["version"] != 1
            or not isinstance(manifest.get("sources"), dict) or set(manifest["sources"]) != {"codex", "hermes"}
            or manifest["sources"].get("codex") != candidate
            or not isinstance(manifest.get("files"), list)):
        raise Hold("package manifest does not bind the selected Codex revision")
    entries = {}
    expected = {}
    seen = set()
    for row in manifest["files"]:
        if not isinstance(row, dict) or not isinstance(row.get("path"), str) or row["path"] in seen:
            raise Hold("invalid or duplicate package manifest path")
        path = row["path"]
        seen.add(path)
        if not path.startswith("codex/"):
            if row.get("source") == "codex":
                raise Hold("Codex source outside its nested entry")
            continue
        fields = {"path", "source", "commit", "source_path", "git_blob", "sha256", "size", "git_mode"}
        relative = path[len("codex/"):]
        pure = PurePosixPath(relative)
        if (set(row) != fields or row["source"] != "codex" or row["commit"] != candidate
                or row["source_path"] != relative or not relative or "\\" in relative or pure.is_absolute()
                or any(ord(character) < 32 for character in relative)
                or str(pure) != relative or any(part in (".", "..") for part in pure.parts)
                or not isinstance(row["git_blob"], str) or not COMMIT.fullmatch(row["git_blob"])
                or not isinstance(row["sha256"], str) or not HASH.fullmatch(row["sha256"])
                or type(row["size"]) is not int or not 0 <= row["size"] <= PACKAGE_BYTES_LIMIT
                or row["git_mode"] not in ("100644", "100755")):
            raise Hold("invalid Codex manifest entry")
        entries[path] = row
        proof = (row["size"], row["sha256"])
        if row["git_blob"] in expected and expected[row["git_blob"]] != proof:
            raise Hold("conflicting proof for one blob")
        expected[row["git_blob"]] = proof
    if (len(entries) > PACKAGE_ENTRY_LIMIT or not REQUIRED_CODEX_FILES.issubset(
            {path[len("codex/"):] for path in entries}) or sum(size for size, _ in expected.values()) > PACKAGE_BYTES_LIMIT):
        raise Hold("Codex manifest is incomplete or too large")
    tree = {}
    for raw in git_bytes(root, "ls-tree", "-r", "-z", "--full-tree", package_commit,
                         "--", "PACKAGE_MANIFEST.json", "codex").split(b"\0"):
        if not raw:
            continue
        meta, path = raw.split(b"\t", 1)
        mode, kind, blob = meta.decode("ascii").split(" ")
        name = path.decode("utf-8")
        if mode not in ("100644", "100755") or kind != "blob" or name in tree:
            raise Hold("package contains an unsafe tree entry")
        tree[name] = (mode, blob)
    manifest_blob = hashlib.sha1(b"blob " + str(len(manifest_raw)).encode("ascii") + b"\0" + manifest_raw).hexdigest()
    manifest_entry = tree.pop("PACKAGE_MANIFEST.json", None)
    if manifest_entry is None or manifest_entry[1] != manifest_blob or set(tree) != set(entries):
        raise Hold("manifest or Codex package tree differs from the pinned commit")
    if any(tree[path] != (row["git_mode"], row["git_blob"]) for path, row in entries.items()):
        raise Hold("Codex package modes or blobs differ from the pinned manifest")
    blobs = sorted(expected)
    request = b"".join(blob.encode("ascii") + b"\n" for blob in blobs)
    headers = git_bytes(root, "cat-file", "--batch-check", stdin=request).splitlines()
    if len(headers) != len(blobs) or any(header != f"{blob} blob {expected[blob][0]}".encode("ascii")
                                         for blob, header in zip(blobs, headers)):
        raise Hold("package blob sizes differ")
    data = git_bytes(root, "cat-file", "--batch", stdin=request)
    offset = 0
    for blob in blobs:
        size, digest = expected[blob]
        header = f"{blob} blob {size}\n".encode("ascii")
        if data[offset:offset + len(header)] != header:
            raise Hold("invalid package blob stream")
        offset += len(header)
        body = data[offset:offset + size]
        offset += size
        if len(body) != size or hashlib.sha256(body).hexdigest() != digest or data[offset:offset + 1] != b"\n":
            raise Hold("package blob content differs from the manifest")
        offset += 1
    if offset != len(data):
        raise Hold("unexpected package blob data")
    return root


def timestamp(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def recorded_utc(value):
    if isinstance(value, str) and UTC.fullmatch(value):
        try:
            datetime.fromisoformat(value)
            return value
        except ValueError:
            pass
    return None


def work_manifest(value):
    if not isinstance(value, dict) or len(value) > 128:
        raise Hold("the synthetic work-list allowlist must contain at most 128 orders")
    for item, entry in value.items():
        if (not ITEM.fullmatch(item) or not isinstance(entry, dict)
                or set(entry) not in ({"input_sha256"}, {"input_sha256", "report", "report_sha256"})
                or not isinstance(entry["input_sha256"], str) or not HASH.fullmatch(entry["input_sha256"])):
            raise Hold("invalid synthetic work-list input pin")
        if "report" in entry and (not isinstance(entry["report"], str) or not REPORT.fullmatch(entry["report"])
                                 or not isinstance(entry["report_sha256"], str)
                                 or not HASH.fullmatch(entry["report_sha256"])):
            raise Hold("invalid synthetic work-list report pin")
    return value


def pinned_text(path, digest):
    try:
        data = read_bytes(path, MAX_ARTIFACT)
        if hashlib.sha256(data).hexdigest() == digest and "\x00" not in data.decode("utf-8-sig"):
            return data
    except (OSError, ValueError):
        pass
    return None


class Bridge:
    def __init__(self, binding_path: Path, binding_sha256: str, candidate: str, viewer_path: Path,
                 *, latest: CurrentViewer | None = None, source_verifier=None):
        if not HASH.fullmatch(binding_sha256):
            raise Hold("binding hash is required")
        if not COMMIT.fullmatch(candidate):
            raise Hold("an exact lowercase 40-character candidate commit is required")
        binding, raw = read_object(binding_path)
        if hashlib.sha256(raw).hexdigest() != binding_sha256:
            raise Hold("binding pin differs")
        if (binding.get("schema") != "ech.av20.codex-live-binding.v1"
                or binding.get("runtime_commit") != candidate or binding.get("viewer_commit") != VIEWER
                or binding.get("identity_readback_verified") is not True
                or binding.get("runtime_source_verified") is not True):
            raise Hold("binding is not independently attested")
        for key in ("project_id", "worker_id", "run_id", "attestor", "evidence_ref", "runtime_evidence_ref"):
            if not isinstance(binding.get(key), str) or not binding[key].strip():
                raise Hold("binding identity and evidence references are required")
        if not IDENT.fullmatch(binding["run_id"]):
            raise Hold("run label is not safe for the viewer")
        epoch = binding.get("owner_run_generation")
        if type(epoch) is not int or not 0 < epoch <= MAX_SEQ:
            raise Hold("owner epoch must be a positive safe integer")
        self.repo = ordinary(Path(binding["repo_root"]))
        self.desk = ordinary(Path(binding["desk_root"]))
        self.viewer = ordinary(viewer_path)
        self.latest = latest
        self.work_allowlist = None
        self.work_viewer_commit = binding.get("work_list_viewer_commit")
        if "synthetic_work_artifacts" in binding:
            if (latest is None or not isinstance(self.work_viewer_commit, str)
                    or not COMMIT.fullmatch(self.work_viewer_commit)):
                raise Hold("work-list evidence requires the exact compatible shared Viewer pin")
            self.work_allowlist = work_manifest(binding["synthetic_work_artifacts"])
        if latest is not None and any(self.viewer == root or self.viewer in root.parents or root in self.viewer.parents
                                      for root in (self.repo, self.desk)):
            raise Hold("shared Viewer releases must be outside the repo and desk")
        binding_dir = ordinary(binding_path).parent
        if any(binding_dir == root or root in binding_dir.parents for root in (self.repo, self.desk, self.viewer)):
            raise Hold("binding must be outside the repo, desk, and viewer")
        package_fields = {"package_commit", "package_manifest_sha256"} & set(binding)
        self.package_commit = None
        self.package_manifest_sha256 = None
        self.package_root = None
        self.source_verifier = source_verifier
        if source_verifier is not None:
            if package_fields or not source_verifier(self.repo, candidate):
                raise Hold("runtime extraction does not match the release pin")
        elif package_fields:
            if package_fields != {"package_commit", "package_manifest_sha256"}:
                raise Hold("both package pins are required")
            package_commit = binding["package_commit"]
            manifest_sha256 = binding["package_manifest_sha256"]
            if (not isinstance(package_commit, str) or not COMMIT.fullmatch(package_commit)
                    or not isinstance(manifest_sha256, str) or not HASH.fullmatch(manifest_sha256)):
                raise Hold("invalid package commit or manifest pin")
            package_root = ordinary(self.repo.parent)
            if binding_dir == package_root or package_root in binding_dir.parents:
                raise Hold("binding must be outside the package checkout")
            self.package_root = verify_package(self.repo, candidate, package_commit, manifest_sha256)
            self.package_commit = package_commit
            self.package_manifest_sha256 = manifest_sha256
        elif not repo_is_pinned(self.repo, candidate):
            raise Hold("runtime checkout does not match the clean pin")
        self.files = None
        if latest is None:
            manifest, manifest_raw = read_object(self.viewer / "viewer-release.json")
            if (hashlib.sha256(manifest_raw).hexdigest() != RELEASE_MANIFEST_SHA256
                    or manifest.get("sourceCommit") != VIEWER or not isinstance(manifest.get("files"), dict)):
                raise Hold("viewer release manifest differs")
            self.files = manifest["files"]
        self.project = binding["project_id"]
        self.worker = binding["worker_id"]
        self.epoch = epoch
        self.candidate = candidate
        self.monitor_instance = binding.get("monitor_instance")
        if "monitor_instance" in binding and (not isinstance(self.monitor_instance, str)
                                              or not IDENT.fullmatch(self.monitor_instance)):
            raise Hold("a valid attested monitor instance is required")
        # A new publisher process gets a new source scope. No restart sequence
        # or continuity is asserted without explicit reattachment.
        self.scope = {"source": "codex-objectives-" + uuid4().hex, "run": binding["run_id"],
                      "worker": "worker", "queue": "receiving"}
        self.last_seq = None
        self.last_digest = None
        self.last_ms = None
        self.last_packet_seq = None
        self.last_facts = None
        self.work_witnesses = {}
        self.published_work = {}
        self.lock = threading.Lock()

    def source_is_pinned(self) -> bool:
        if self.source_verifier is not None:
            return self.source_verifier(self.repo, self.candidate)
        if self.package_root is None:
            return repo_is_pinned(self.repo, self.candidate)
        return (ordinary(self.repo).parent == self.package_root
                and package_is_clean(self.package_root, self.package_commit)
                and hashlib.sha256(read_bytes(self.package_root / "PACKAGE_MANIFEST.json")).hexdigest()
                == self.package_manifest_sha256)

    def binding_matches(self) -> bool:
        roles, _ = read_object(self.desk / "native-roles.json")
        sessions = roles.get("sessions")
        worker = sessions.get("worker") if isinstance(sessions, dict) else None
        repo = roles.get("repo")
        return (roles.get("version") == 1 and roles.get("project_id") == self.project
                and isinstance(worker, dict) and worker.get("id") == self.worker
                and isinstance(repo, str) and os.path.normcase(os.path.abspath(repo)) ==
                os.path.normcase(os.path.abspath(self.repo)))

    def source_settings(self) -> bytes:
        data = {"enabled": True, "endpoint": "/observations.json", "provenance": "producer",
                "producer": PRODUCER, "version": 2, "scope": self.scope}
        return json.dumps(data, separators=(",", ":")).encode("utf-8")

    def work_list_available(self):
        return (self.work_allowlist is not None
                and self.latest.current()[1]["sourceCommit"] == self.work_viewer_commit)

    def capture_record(self, item):
        captures = []
        for folder in ("inbox", "originals", "no-work"):
            for filename in ("source.json", "metadata.json"):
                try:
                    meta, _ = read_object(self.desk / folder / item / filename)
                except FileNotFoundError:
                    continue
                except (OSError, ValueError):
                    return None
                if (folder == "no-work" or meta.get("number", item) != item
                        or meta.get("source") not in ("mailpit", "desk-drop")):
                    return None
                captures.append((folder, meta["source"], meta.get("received_utc")))
        return captures[0] if captures and all(record == captures[0] for record in captures) else None

    def work_record(self, item, entry, closed):
        capture = self.capture_record(item)
        original = pinned_text(self.desk / "work-orders" / item / "order.md", entry["input_sha256"])
        if capture is None or original is None:
            return None, {}
        lines = original.decode("utf-8-sig").splitlines()
        if lines[:1] != ["Work requested: yes"] or lines[-1:] != ["END OF ORDER"]:
            return None, {}
        matching = [task for task in closed if isinstance(task, dict) and task.get("state") == "closed"
                    and task.get("order_id") == item]
        if len(matching) > 1:
            return None, {}
        task = matching[0] if matching else None
        report = entry.get("report")
        artifacts = {"input": original}
        if task is not None and report and isinstance(task.get("evidence"), list):
            # Native close evidence must name the independently pinned destination.
            reference = re.compile(r"(?<![\w./:\\-])(?:runtime/)?" + re.escape(report) + r"(?![\w/\\-]|\.[\w.])")
            close_evidence = task["evidence"][-1:]
            if close_evidence and isinstance(close_evidence[0], list):
                close_evidence = close_evidence[0]
            if any(isinstance(note, str) and reference.search(note.replace("\\", "/")) for note in close_evidence):
                output = pinned_text(self.desk / Path(report), entry["report_sha256"])
                if output is not None:
                    artifacts["output"] = output
        row = {"item": item, "receivedAt": recorded_utc(capture[2]), "complete": task is not None,
               "completedAt": recorded_utc(task.get("closed_utc")) if task is not None else None,
               "input": True, "output": "output" in artifacts}
        return row, artifacts

    def work_stamp(self, row, seq):
        stamp = (row["receivedAt"], row["complete"], row["completedAt"])
        previous = self.work_witnesses.get(row["item"])
        if previous is not None and (stamp[0] != previous[0]
                or previous[1] and stamp[1:] != previous[1:]
                or seq == self.last_seq and stamp != previous):
            raise Hold("work timestamps changed within the attached source")
        return stamp

    def work_artifact(self, item, kind):
        entry = (self.work_allowlist or {}).get(item)
        if entry is None or not self.work_list_available():
            raise Hold("work artifact is not allowlisted")
        with self.lock:
            now = time.time_ns() // 1_000_000
            if (not self.published_work.get(item, {}).get(kind)
                    or not self.last_ms <= now < self.last_ms + PUBLICATION_LIFETIME_MS):
                raise Hold("work artifact was not published")
            state, raw = self.current_source()
            self.source_digest(state["revision"], raw)
            row, artifacts = self.work_record(item, entry, state["closed"])
            if not self.binding_matches() or row is None or kind not in artifacts:
                raise Hold("work artifact is unavailable")
            self.work_stamp(row, state["revision"])
            return artifacts[kind]

    def current_source(self):
        if not self.source_is_pinned() or not self.binding_matches():
            raise Hold("source identity changed or is unavailable")
        state, raw = read_object(self.desk / "current-objectives.json")
        if not self.binding_matches():
            raise Hold("source identity changed during observation")
        run, seq, events = state.get("run"), state.get("revision"), state.get("owner_events")
        if (state.get("schema") != "ethos.current-objectives.v1" or not isinstance(run, dict)
                or type(seq) is not int or not 0 <= seq <= MAX_SEQ
                or type(run.get("generation")) is not int or run.get("generation") != seq
                or type(run.get("owner_run_generation")) is not int or run.get("owner_run_generation") != self.epoch
                or type(run.get("owner_stop")) is not bool or type(run.get("on")) is not bool
                or not isinstance(state.get("closed"), list)
                or not isinstance(events, list)
                or not any(isinstance(event, dict) and event.get("action") == "run"
                           and type(event.get("revision")) is int and event["revision"] == self.epoch
                           for event in events)):
            raise Hold("owner epoch or objective state is unavailable")
        return state, raw

    def source_digest(self, seq, raw):
        digest = hashlib.sha256(raw).hexdigest()
        if self.last_seq is not None and (seq < self.last_seq or seq == self.last_seq and digest != self.last_digest):
            raise Hold("objective sequence regressed or changed at the same revision")
        return digest

    @staticmethod
    def _native_worker_start(receipts, action, turn, *, states=("started", "consumed")):
        key, submission = action.get("receipt_key"), action.get("submission_id")
        if (not isinstance(key, str) or not IDENT.fullmatch(key) or not isinstance(submission, str)
                or not IDENT.fullmatch(submission) or not isinstance(receipts, dict)):
            return False
        receipt = receipts.get(key)
        return (isinstance(receipt, dict) and receipt.get("sender") == "monitor" and receipt.get("role") == "worker"
                and receipt.get("identity_source") == "native-client-submit" and receipt.get("method") == "turn/start"
                and receipt.get("state") in states and receipt.get("turn_id") == turn
                and receipt.get("submission_id") == submission)

    def _recovered_order_witnessed(self, order, turn, action, prior_turn, actions, native):
        # Recovery is not a new source of work facts. Require both exact
        # monitor attempts and the previously consumed native start, then
        # prove this recovered turn is working on an actually admitted order.
        original_key = f"wake:worker:order:{order}:{self.epoch}"
        original = actions.get(original_key)
        revision = action.get("order_revision")
        sessions = native.get("sessions")
        worker = sessions.get("worker") if isinstance(sessions, dict) else None
        receipts = native.get("receipts")
        if (not isinstance(original, dict) or original.get("kind") != "wake" or original.get("role") != "worker"
                or original.get("order") != order or original.get("outcome") != "started"
                or original.get("order_result") != "unclaimed-read-only-once" or original.get("turn_id") != prior_turn
                or type(original.get("order_attempt")) is not int or original["order_attempt"] != 0
                or type(action.get("order_attempt")) is not int or action["order_attempt"] != 1
                or any(type(entry.get("order_owner_epoch")) is not int or entry["order_owner_epoch"] != self.epoch
                       for entry in (original, action))
                or type(revision) is not int or not self.epoch <= revision < MAX_SEQ
                or type(original.get("order_revision")) is not int or original["order_revision"] != revision
                or prior_turn == turn or action.get("covered_turn") != prior_turn
                or original.get("submission_id") == action.get("submission_id")
                or original.get("receipt_key") == action.get("receipt_key")
                or native.get("version") != 1 or native.get("project_id") != self.project
                or not isinstance(worker, dict) or worker.get("id") != self.worker
                or not self._native_worker_start(receipts, original, prior_turn, states=("consumed",))
                or not self._native_worker_start(receipts, action, turn)):
            return False
        try:
            state, _ = read_object(self.desk / "current-objectives.json")
        except (OSError, ValueError):
            return False
        task, run, current = state.get("task"), state.get("run"), state.get("revision")
        return (state.get("schema") == "ethos.current-objectives.v1"
                and isinstance(task, dict) and task.get("order_id") == order and task.get("state") == "active"
                and isinstance(run, dict) and type(current) is int and revision < current <= MAX_SEQ
                and type(run.get("generation")) is int and run["generation"] == current
                and type(run.get("owner_run_generation")) is int and run["owner_run_generation"] == self.epoch
                and run.get("on") is True and run.get("owner_stop") is False)

    def working_until(self, order, now_ms):
        """Join the monitor's current native turn to its exact order offer and owner Run."""
        try:
            status, _ = read_object(self.desk / "monitor-status.json")
            ledger, _ = read_object(self.desk / "monitor.json")
            native, _ = read_object(self.desk / "native-roles.json")
        except (OSError, ValueError):
            return None
        observed_at = status.get("at")
        roles = status.get("roles")
        worker = roles.get("worker") if isinstance(roles, dict) else None
        if (status.get("monitor_instance") != self.monitor_instance or status.get("phase") != "running"
                or status.get("explicit_run_required") is not False or status.get("problem") is not None
                or type(observed_at) not in (int, float)
                or not (now_ms - MONITOR_FRESH_MS) / 1000 < observed_at <= now_ms / 1000
                or not isinstance(worker, dict) or worker.get("thread_id") != self.worker
                or worker.get("status") != "active" or worker.get("approval_open") is not False
                or worker.get("open_requests") != [] or worker.get("unverified_turns")):
            return None
        turn = worker.get("active_turn")
        actions, started = ledger.get("actions"), ledger.get("started_turns")
        if (not isinstance(turn, str) or not IDENT.fullmatch(turn)
                or worker.get("last_turn") != {"id": turn, "status": "inProgress"}
                or ledger.get("version") != 1 or not isinstance(actions, dict)
                or not isinstance(started, dict) or started.get("worker") != turn):
            return None
        offer_key = re.compile(rf"wake:worker:(?:order|wait-evidence):{re.escape(order)}:{self.epoch}"
                               r"(?::retry:[A-Za-z0-9][A-Za-z0-9_.:-]{0,127})?")
        recovered_key = re.compile(rf"wake:worker:order:{re.escape(order)}:{self.epoch}"
                                   r":unclaimed-reoffer:([A-Za-z0-9][A-Za-z0-9_.:-]{0,127})")
        matches = []
        for key, action in actions.items():
            if (not isinstance(action, dict) or action.get("kind") != "wake" or action.get("role") != "worker"
                    or action.get("order") != order or action.get("turn_id") != turn
                    or action.get("outcome") != "started" or action.get("order_result")):
                continue
            if offer_key.fullmatch(key):
                matches.append((action, None))
            elif prior := recovered_key.fullmatch(key):
                matches.append((action, prior[1]))
        if len(matches) != 1:
            return None
        action, prior_turn = matches[0]
        witnessed = (self._native_worker_start(native.get("receipts"), action, turn)
                     if prior_turn is None else
                     self._recovered_order_witnessed(order, turn, action, prior_turn, actions, native))
        if not witnessed:
            return None
        return int(observed_at * 1000) + MONITOR_FRESH_MS

    def publication(self, *, project=None) -> bytes:
        # A renderer may add its final projection here, inside the same
        # transaction consulted by work_artifact(). A rejected packet cannot
        # grant Work hrefs or refresh the last accepted publication.
        with self.lock:
            state, raw = self.current_source()
            seq = state["revision"]
            digest = self.source_digest(seq, raw)
            facts = {}
            working_expiry = None
            task = state.get("task")
            if task is not None:
                if (not isinstance(task, dict) or task.get("state") not in ("active", "waiting")
                        or not isinstance(task.get("id"), str) or not task["id"].strip()
                        or type(task.get("revision")) is not int or task["revision"] < 1
                        or "scope" not in task or not isinstance(task.get("dependencies"), list)
                        or not isinstance(task.get("evidence"), list)):
                    raise Hold("current task is invalid")
                order = task.get("order_id")
                if isinstance(order, str) and ITEM.fullmatch(order):
                    if task["state"] == "waiting" and (not isinstance(task.get("wait_for"), str)
                                                        or not task["wait_for"].strip()):
                        raise Hold("waiting dependency is unavailable")
                    facts["activity"] = {"phase": "assigned" if task["state"] == "active" else "waiting.dependency",
                                         "item": order}
                    if (self.monitor_instance is not None and task["state"] == "active"
                            and state["run"]["on"] and not state["run"]["owner_stop"]):
                        working_expiry = self.working_until(order, time.time_ns() // 1_000_000)
            work = {}
            stamps = dict(self.work_witnesses)
            has_work_list = self.work_list_available()
            if has_work_list:
                for item, entry in sorted(self.work_allowlist.items()):
                    row, _ = self.work_record(item, entry, state["closed"])
                    if row is not None:
                        stamps[item] = self.work_stamp(row, seq)
                        work[item] = row
                if not self.binding_matches():
                    raise Hold("source identity changed during work-list observation")
            if working_expiry is not None and (raw != read_bytes(self.desk / "current-objectives.json")
                                              or not self.binding_matches()):
                raise Hold("source identity or objective changed during native activity observation")
            now_ms = time.time_ns() // 1_000_000
            if self.last_ms is not None and now_ms <= self.last_ms:
                raise Hold("publication clock did not advance")
            expires_ms = now_ms + PUBLICATION_LIFETIME_MS
            if working_expiry is not None and now_ms < working_expiry:
                facts["activity"]["phase"] = "working"
                expires_ms = min(expires_ms, working_expiry)
            packet_seq = seq
            if self.monitor_instance is not None and self.last_packet_seq is not None:
                # The objective and optional Work records keep their native revision.
                # The Viewer cursor also advances when verified current activity changes.
                changed = seq != self.last_seq or facts != self.last_facts
                packet_seq = max(seq, self.last_packet_seq + int(changed))
                if packet_seq > MAX_SEQ:
                    raise Hold("viewer snapshot cursor exhausted")
            recheckpoint = self.last_packet_seq is not None and packet_seq > self.last_packet_seq and bool(facts)
            data = {"profile": PROFILE, "provenance": "producer", "producer": PRODUCER,
                    "generatedAt": timestamp(now_ms), "expiresAt": timestamp(expires_ms),
                    "recheckpoint": recheckpoint, "version": 2, "scope": self.scope,
                    "packets": [{"kind": "snapshot", "seq": packet_seq, "facts": facts}]}
            if has_work_list:
                data["workRecords"] = list(work.values())
            try:
                body = (json.dumps(data, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
                        if project is None else project(data, digest))
            except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
                self.published_work = {}
                raise
            self.last_seq, self.last_digest, self.last_ms = seq, digest, now_ms
            self.last_packet_seq, self.last_facts = packet_seq, facts
            self.work_witnesses, self.published_work = stamps, work
            return body

    def viewer_asset(self, name: str) -> tuple[bytes, str]:
        parts = PurePosixPath(name)
        if name != str(parts) or any(part in (".", "..") for part in parts.parts):
            raise Hold("invalid viewer path")
        entry = self.files.get(name)
        if not isinstance(entry, dict) or not isinstance(entry.get("sha256"), str):
            raise Hold("not a managed viewer asset")
        data = read_bytes(self.viewer.joinpath(*parts.parts), 20_000_000)
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise Hold("viewer asset differs")
        suffix = parts.suffix.lower()
        kind = {".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
                ".html": "text/html"}.get(suffix, mimetypes.guess_type(name)[0] or "application/octet-stream")
        return data, kind


def handler_for(bridge: Bridge):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_GET(self):
            latest = getattr(bridge, 'latest', None)
            if latest is not None and self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':
                self.send_error(421)
                return
            request = urlsplit(self.path)
            studio = (latest is not None and request.query == 'studio=1'
                      and request.path.endswith('/prototype/index.html'))
            if (request.query and not studio) or request.fragment or "%" in request.path:
                self.send_error(404)
                return
            if request.path == "/":
                self.send_response(302)
                self.send_header("Location", "/prototype/")
                self.end_headers()
                return
            headers = ()
            try:
                if request.path == "/prototype/observation-source.json":
                    body, kind = bridge.source_settings(), "application/json"
                elif request.path == "/observations.json":
                    body, kind = bridge.publication(), "application/json"
                elif match := ARTIFACT.fullmatch(request.path):
                    if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                        self.send_error(421)
                        return
                    try:
                        body = bridge.work_artifact(*match.groups())
                    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
                        self.send_error(404)
                        return
                    kind = "text/plain; charset=utf-8"
                    headers = (("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                               ("Content-Security-Policy", "default-src 'none'; sandbox"))
                elif latest is not None:
                    body, kind, headers = latest.response(request.path, source_config=bridge.source_settings,
                                                          shared_music=music_overlay)
                else:
                    name = 'prototype/index.html' if request.path == '/prototype/' else request.path.lstrip('/')
                    body, kind = bridge.viewer_asset(name)
            except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--binding-sha256", required=True)
    parser.add_argument("--candidate-commit", required=True)
    viewers = parser.add_mutually_exclusive_group(required=True)
    viewers.add_argument("--viewer", type=Path, help="the exact pinned Viewer for judged runs")
    viewers.add_argument("--viewer-current", type=Path, help="shared release root and current.json for normal viewing")
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be explicit and valid")
    latest = CurrentViewer(args.viewer_current) if args.viewer_current else None
    bridge = Bridge(args.binding, args.binding_sha256, args.candidate_commit,
                    latest.root if latest is not None else args.viewer, latest=latest)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler_for(bridge)) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
