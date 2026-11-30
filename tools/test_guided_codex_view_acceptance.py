"""Disposable, independent PS-03 Viewer acceptance; no live desk or native turns."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from codex_desk_live import branded_handler, make_bridge, sealed_viewer
from viewer_current import COMMIT, SHA256, CurrentViewer


REVISION = "a" * 40
ROOT = Path(__file__).resolve().parents[1]
ORDER = b"Work requested: yes\nWrite runtime/output/sample-report.json\nEND OF ORDER\n"
REPORT = b'{"item":"000001","status":"accepted-synthetic-fixture"}\n'


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def json_file(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(data, sort_keys=True, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    return raw


def verified_package(package, *, viewer_commit=REVISION, release_commit=REVISION):
    content = {"prototype/index.html": b"<head></head><body>Agent Desk acceptance</body>",
               "prototype/observation-source.json": b'{"enabled":false}'}
    for name, raw in content.items():
        path = package / "visualizer" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    hashes = {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in content.items()}
    viewer = json_file(package / "visualizer" / "viewer-release.json", {
        "profile": "agent-visualizer.static-release.v1", "sourceCommit": viewer_commit, "files": hashes})
    release = json_file(package / "contest-release.json", {
        "profile": "agentdesk.contest-release.v1", "distribution": "post-submission-guided",
        "sourceCommit": release_commit, "viewerManifestSha256": sha(viewer),
        "files": {"visualizer/viewer-release.json": {"bytes": len(viewer), "sha256": sha(viewer)},
                  **{"visualizer/" + key: value for key, value in hashes.items()}}})
    return sha(release), sha(viewer)


def read_object(path):
    raw = path.read_bytes()
    return json.loads(raw), raw


def handle_get(Handler, path, host="127.0.0.1:8765"):
    """Drive the real HTTP handler, without claiming a port or starting a process."""
    handler = object.__new__(Handler)
    headers = {}
    handler.path = path
    handler.headers = {"Host":host}
    handler.server = SimpleNamespace(server_port=8765)
    handler.wfile = io.BytesIO()
    def code(value, *_): handler.result_code = value
    handler.send_response = handler.send_error = code
    handler.send_header = lambda k,v: headers.update({k:v})
    handler.end_headers = lambda:None
    handler.do_GET()
    return handler.result_code, headers, handler.wfile.getvalue()


PACKAGE_READ = SimpleNamespace(COMMIT=COMMIT, HASH=SHA256, CurrentViewer=CurrentViewer,
                               Hold=ValueError, read_object=read_object,
                               ordinary=lambda path: path.resolve(strict=True))


class SealedViewerAcceptance(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.package = self.root / "package"
        self.pin, self.viewer_pin = verified_package(self.package)

    def test_renderer_commit_and_manifest_pin_come_from_actual_bytes(self):
        viewer = sealed_viewer(PACKAGE_READ, self.package, self.pin)
        data, mime, headers = viewer.response("/prototype/")
        self.assertEqual(dict(headers)["X-Workshop-Viewer-Commit"], REVISION)
        self.assertEqual(mime.split(";")[0], "text/html")
        self.assertIn(self.viewer_pin.encode(), data)
        self.assertIn(b"Agent Desk acceptance", data)
        with self.assertRaises(ValueError):
            sealed_viewer(PACKAGE_READ, self.package, "0" * 64)

    def test_matching_manifest_pin_cannot_hide_different_viewer_commit(self):
        wrong, _ = verified_package(self.package, viewer_commit="b" * 40)
        with self.assertRaises(ValueError):
            sealed_viewer(PACKAGE_READ, self.package, wrong)

    def test_file_changed_after_validation_is_still_refused(self):
        viewer = sealed_viewer(PACKAGE_READ, self.package, self.pin)
        path = self.package / "visualizer" / "prototype" / "index.html"
        path.write_bytes(path.read_bytes().replace(b"acceptance", b"mismatched"))
        with self.assertRaises(ValueError):
            viewer.response("/prototype/")


class LocalBridgeAcceptance(unittest.TestCase):
    def setUp(self):
        # An ordinary, independently pinned checkout established without touching the real user's Git state.
        import codex_av20_bridge
        self.base = codex_av20_bridge
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo, self.desk, self.package = (self.root / name for name in ("codex", "desk", "package"))
        self.repo.mkdir()
        self.git("init", "-q")
        (self.repo / "synthetic-source.txt").write_bytes(b"one disposable source")
        self.git("add", "synthetic-source.txt")
        self.git("-c", "user.name=Local Fixture", "-c", "user.email=fixture@agentware.test",
                 "-c", "commit.gpgsign=false", "-c", "core.hooksPath=.", "commit", "-qm", "fixture")
        self.revision = self.git("rev-parse", "HEAD").strip()
        for folder in ("inbox", "originals", "no-work", "output", "work-orders/000001", "records/inbox-replies"):
            (self.desk / folder).mkdir(parents=True, exist_ok=True)
        (self.desk / "work-orders/000001/order.md").write_bytes(ORDER)
        (self.desk / "output/sample-report.json").write_bytes(REPORT)
        json_file(self.desk / "originals/000001/metadata.json", {"number": "000001", "source": "desk-drop",
                  "received_utc": "2026-11-30T12:00:00Z"})
        self.roles = {"version": 1, "project_id": "synthetic-project-one", "repo": str(self.repo),
                      "sessions": {"worker": {"id": "synthetic-worker-one"}}}
        json_file(self.desk / "native-roles.json", self.roles)
        # Build genuine signed, applied owner events using the shipped runtime, but purely in disposable paths.
        with patch.object(sys, "path", [str(ROOT / "codex"), *sys.path]):
            from ethos.owner import OwnerAuthority
            from ethos.state import ObjectiveStore
        self.authority = OwnerAuthority.initialize(self.desk, self.root / "test-owner.key")
        self.store = ObjectiveStore(self.desk)
        self.control("start", 0)
        self.store.admit("fixture-000001", {"sample":"disposable synthetic stock"}, order_id="000001")
        self.state = self.store.close("fixture-000001",1,["Saved runtime/output/sample-report.json."])
        self.epoch = self.state["run"]["owner_run_generation"]
        self.pin, _ = verified_package(self.package)
        self.viewer = sealed_viewer(self.base, self.package, self.pin)
        self.binding_path = self.root / "bindings" / "local.json"
        self.binding = {"schema": "ech.av20.codex-live-binding.v1", "runtime_commit": self.revision,
                        "viewer_commit": self.base.VIEWER, "release_manifest_sha256": self.pin,
                        "identity_readback_verified": True, "runtime_source_verified": True,
                        "repo_root": str(self.repo), "desk_root": str(self.desk), "owner_run_generation": self.epoch,
                        "project_id": self.roles["project_id"], "worker_id": self.roles["sessions"]["worker"]["id"],
                        "run_id": "synthetic-fixture", "attestor": "test fixture", "evidence_ref": "temporary metadata",
                        "runtime_evidence_ref": "temporary metadata", "work_list_viewer_commit": REVISION,
                        "synthetic_work_artifacts": {"000001": {"input_sha256": sha(ORDER),
                            "report": "output/sample-report.json", "report_sha256": sha(REPORT)}},
                        "sample": {"item":"000001", "route":"drop"}}
        self.stamp = time.time_ns()
        clock_patch = patch.object(self.base.time, "time_ns", side_effect=lambda: self.stamp)
        clock_patch.start()
        self.addCleanup(clock_patch.stop)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True,
                              capture_output=True, text=True).stdout

    def control(self, action, owner_revision):
        command = f"fixture-{action}-{owner_revision}"
        payload = {"action":action, "reason":"Synthetic temporary acceptance test", "owner_revision":owner_revision}
        if action == "start": payload.update(objective="Process one synthetic fixture.", mode="rolling")
        envelope = self.authority.sign(command, payload)
        return self.authority.apply_run_control(self.store, command, envelope)

    def make_bridge(self, *, binding=None, pin=None):
        raw = json_file(self.binding_path, self.binding if binding is None else binding)
        return make_bridge(self.base)(self.binding_path, sha(raw) if pin is None else pin,
                                      self.revision, self.package, latest=self.viewer)

    def response(self, bridge, url, *, host="127.0.0.1:8765"):
        self.stamp += 5_000_000
        return handle_get(self.base.handler_for(bridge), url, host)

    def test_only_published_independently_pinned_item_can_open_its_actual_input_and_output(self):
        bridge = self.make_bridge()
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/input")[0],404)
        code, _, raw = self.response(bridge,"/observations.json")
        self.assertEqual(code,200)
        row, = json.loads(raw)["workRecords"]
        self.assertTrue(row["input"] and row["output"])
        self.assertEqual(row["item"],"000001")
        for part, expected in (("input",ORDER), ("output",REPORT)):
            code, headers, data = self.response(bridge,f"/work-artifacts/000001/{part}")
            self.assertEqual((code, data),(200, expected))
            self.assertEqual(headers["Content-Type"],"text/plain; charset=utf-8")
            self.assertEqual(headers["X-Content-Type-Options"],"nosniff")
            self.assertIn("sandbox",headers["Content-Security-Policy"])
        self.assertEqual(self.response(bridge,"/work-artifacts/000002/output")[0],404)
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/output",host="example.invalid")[0],421)
        (self.desk / "output/sample-report.json").write_bytes(b"wrong report")
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/output")[0],404)

    def test_stale_publication_and_different_project_fail_closed_without_cached_artifacts(self):
        bridge = self.make_bridge()
        self.assertEqual(self.response(bridge,"/observations.json")[0],200)
        self.stamp += (self.base.PUBLICATION_LIFETIME_MS + 1) * 1_000_000
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/input")[0],404)
        self.assertEqual(self.response(bridge,"/observations.json")[0],200)  # actual same-source recheck
        foreign = {**self.roles, "project_id":"a-different-project"}
        json_file(self.desk / "native-roles.json", foreign)
        self.assertEqual(self.response(bridge,"/observations.json")[0],503)
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/output")[0],404)

    def test_stop_preserves_verified_links_but_run_change_requires_new_binding_and_fresh_publication(self):
        bridge = self.make_bridge()
        self.assertEqual(self.response(bridge,"/observations.json")[0],200)
        stopped = self.control("stop", self.epoch)
        code, _, raw = self.response(bridge,"/observations.json")
        self.assertEqual(code,200)
        self.assertEqual(json.loads(raw)["packets"][-1]["facts"]["activity"]["phase"],"stopped.owner")
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/output")[2],REPORT)
        stopped_scope = bridge.scope
        resumed = self.control("start",stopped["owner_events"][-1]["revision"])
        self.assertEqual(self.response(bridge,"/observations.json")[0],503)
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/output")[0],404)
        rebound = self.make_bridge(binding={**self.binding,"owner_run_generation":resumed["run"]["owner_run_generation"]})
        self.assertNotEqual(rebound.scope,stopped_scope)
        self.assertEqual(self.response(rebound,"/work-artifacts/000001/output")[0],404)
        self.assertEqual(self.response(rebound,"/observations.json")[0],200)
        self.assertEqual(self.response(rebound,"/work-artifacts/000001/output")[2],REPORT)


class GuidedPackageFixture:
    def prepare(self, route, *, close=True):
        import guided_codex_view as guided
        self.guided = guided
        self.base = guided.base
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.package = self.root / "real-extracted-layout"
        self.repo = self.package / "codex"
        self.desk = self.repo / ".agentware" / "judge-sample" / "desk"
        self.binding_path = self.root / "independent" / "stock-binding.json"
        verified_package(self.package)
        manifest_path = self.package / "contest-release.json"
        manifest, _ = read_object(manifest_path)
        for name in guided._MINIMUM - manifest["files"].keys():
            path = self.package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            raw = (ROOT / name).read_bytes()
            path.write_bytes(raw)
            manifest["files"][name] = {"sourcePath":name, "bytes":len(raw), "sha256":sha(raw)}
        self.pin = sha(json_file(manifest_path,manifest))
        for folder in ("inbox", "originals", "no-work", "output", "work-orders/000001", "records/inbox-replies"):
            (self.desk / folder).mkdir(parents=True, exist_ok=True)
        self.report_path = f"output/p3-judge-sample-{route}.json"
        self.order = ORDER.replace(b"output/sample-report.json",self.report_path.encode())
        (self.desk / "work-orders/000001/order.md").write_bytes(self.order)
        (self.desk / self.report_path).write_bytes(REPORT)
        capture = self.desk / "originals/000001"
        meta = {"number":"000001","received_utc":"2026-11-30T12:00:00Z"}
        (capture / "files").mkdir(parents=True)
        if route == "email":
            self.message = "<p3-judge-sample@agentware.test>"
            self.outgoing = "<fixture-result@agentware.test>"
            meta.update(source="mailpit",source_key="mailpit:fixture-delivery",message_id=self.message,
                        from_address="p3-supplier@agentware.test",recipient="receiving@agentware.test")
            captured = {"message.eml":b"Subject: stock receiving sample\r\n\r\nFixture only.\r\n"}
        else:
            meta.update(source="desk-drop",source_key="desk-drop:judge-receiving-sample")
            captured = {"files/001-message.txt":b"Check this stock packing slip.\n", "files/002-packing-slip.json":b'{"stock":true}'}
        for name, raw in captured.items(): (capture / name).write_bytes(raw)
        json_file(capture / "metadata.json", meta)
        with patch.object(sys, "path", [str(ROOT / "codex"), *sys.path]):
            from ethos.owner import OwnerAuthority
            from ethos.state import ObjectiveStore
        self.authority = OwnerAuthority.initialize(self.desk, self.desk.parent / "owner.key")
        self.store = ObjectiveStore(self.desk)
        initial = self.control("start",0)
        if close:
            self.store.admit("stock-sample", {"fixture":"stock sample"}, order_id="000001")
            evidence = [f"Saved runtime/{self.report_path}."] + ([f"Sent {self.outgoing}"] if route == "email" else [])
            self.store.close("stock-sample",1,evidence)
        self.epoch = initial["run"]["owner_run_generation"]
        self.ns = time.time_ns()
        clock_ns = patch.object(self.base.time, "time_ns", side_effect=lambda:self.ns)
        clock_sec = patch.object(self.base.time, "time", side_effect=lambda:self.ns/1_000_000_000)
        for manager in (clock_ns,clock_sec):
            manager.start();self.addCleanup(manager.stop)
        self.roles = {"version":1,"project_id":"stock-project-one","repo":str(self.repo),
                      "sessions":{"worker":{"id":"stock-worker-one"}}}
        json_file(self.desk / "native-roles.json", self.roles)
        self.monitor = "one-native-monitor"
        self.beat()
        self.binding = {"schema":"ech.av20.codex-live-binding.v1","runtime_commit":REVISION,
                        "viewer_commit":self.base.VIEWER,"identity_readback_verified":True,
                        "runtime_source_verified":True,"attestor":"independent test","evidence_ref":"fixture",
                        "runtime_evidence_ref":"fixture","project_id":"stock-project-one","worker_id":"stock-worker-one",
                        "run_id":"stock-fixture","owner_run_generation":self.epoch,"monitor_instance":self.monitor,
                        "repo_root":str(self.repo),"desk_root":str(self.desk),"work_list_viewer_commit":REVISION,
                        "release_manifest_sha256":self.pin,
                        "sample":{"item":"000001","route":route,"capture_files":{name:sha(raw) for name,raw in captured.items()}},
                        "synthetic_work_artifacts":{"000001":{"input_sha256":sha(self.order),"report":self.report_path,
                                                              "report_sha256":sha(REPORT)}}}

    def control(self, action, revision):
        ident = f"temporary-stock-{action}-{revision}"
        data = {"action":action,"owner_revision":revision,"reason":"Disposable test; no real work"}
        if action == "start": data.update(objective="Check a temporary stock packing slip.",mode="rolling")
        return self.authority.apply_run_control(self.store,ident,self.authority.sign(ident,data))

    def beat(self, *, monitor=None):
        json_file(self.desk / "monitor-status.json", {"at":self.ns/1_000_000_000,
            "monitor_instance":monitor or self.monitor,"phase":"running","explicit_run_required":False,
            "problem":None,"roles":{"worker":{"thread_id":"stock-worker-one","status":"idle"}}})

    def open(self, binding=None, *, binding_pin=None, release_pin=None):
        raw = json_file(self.binding_path,self.binding if binding is None else binding)
        return self.guided.open_bridge(self.package,self.binding_path,binding_pin or sha(raw),release_pin or self.pin)

    def response(self, bridge, path):
        self.ns += 5_000_000
        return handle_get(branded_handler(self.base,bridge,self.package),path)

    def assert_held(self, bridge):
        self.assertEqual(self.response(bridge,"/observations.json")[0],503)
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/input")[0],404)
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/output")[0],404)


class GuidedPackageAcceptance(GuidedPackageFixture, unittest.TestCase):
    def setUp(self):
        self.prepare("drop")

    def test_rejected_outer_projection_never_authorizes_work_links(self):
        bridge = self.open()
        artifacts = [f"/work-artifacts/000001/{part}" for part in ("input", "output")]
        for expected_cursor in (None, "already-published"):
            before = bridge.last_ms
            if expected_cursor == "already-published":
                self.assertIsNotNone(before)
            with patch.object(bridge, "read_captures", side_effect=self.base.Hold("synthetic projection race")):
                self.assertEqual(self.response(bridge, "/observations.json")[0], 503)
                self.assertEqual(bridge.last_ms, before)
                for path in artifacts:
                    self.assertEqual(self.response(bridge, path)[0], 404)
            self.assertEqual(self.response(bridge, "/observations.json")[0], 200)
            for path in artifacts:
                self.assertEqual(self.response(bridge, path)[0], 200)

    def test_guided_bundle_serves_exact_renderer_and_stock_links_through_stop_and_safe_rebind(self):
        bridge = self.open()
        code, headers, page = self.response(bridge,"/prototype/")
        self.assertEqual(code,200)
        self.assertEqual(headers.get("X-Workshop-Viewer-Commit"),REVISION)
        self.assertIn(b"Agent Desk acceptance",page)
        code, _, raw = self.response(bridge,"/observations.json")
        self.assertEqual(code,200)
        self.assertEqual(json.loads(raw)["packets"][-1]["facts"]["completed"],["000001"])
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/input")[2],self.order)
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/output")[2],REPORT)
        stopped = self.control("stop",self.epoch)
        code, _, raw = self.response(bridge,"/observations.json")
        self.assertEqual(code,200)
        self.assertEqual(json.loads(raw)["packets"][-1]["facts"]["activity"]["phase"],"stopped.owner")
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/output")[2],REPORT)
        resumed = self.control("start",stopped["owner_events"][-1]["revision"])
        self.beat(monitor="second-native-monitor")
        self.assert_held(bridge)
        with self.assertRaises(self.base.Hold):
            self.open()
        newer = self.open({**self.binding,"monitor_instance":"second-native-monitor",
            "owner_run_generation":resumed["run"]["owner_run_generation"]})
        self.assertEqual(self.response(newer,"/work-artifacts/000001/output")[0],404)
        self.assertEqual(self.response(newer,"/observations.json")[0],200)
        self.assertNotEqual(newer.scope,bridge.scope)
        self.assertEqual(self.response(newer,"/work-artifacts/000001/output")[2],REPORT)

    def test_stale_monitor_foreign_project_and_modified_bundle_refuse_feed_and_existing_links(self):
        bridge = self.open()
        self.assertEqual(self.response(bridge,"/observations.json")[0],200)
        self.ns += (self.base.MONITOR_FRESH_MS+1)*1_000_000
        self.assert_held(bridge)
        self.beat()
        self.assertEqual(self.response(bridge,"/observations.json")[0],200)
        json_file(self.desk / "native-roles.json",{**self.roles,"project_id":"another-project"})
        self.assert_held(bridge)
        json_file(self.desk / "native-roles.json",self.roles)
        self.assertEqual(self.response(bridge,"/observations.json")[0],200)
        pinned = self.repo / "ethos/runtime.py"
        pinned.write_bytes(pinned.read_bytes()+b"\n# modified after extraction\n")
        self.assert_held(bridge)

    def test_independent_pins_and_the_exact_desk_root_are_required(self):
        for options in ({"binding_pin":"0"*64},{"release_pin":"0"*64}):
            with self.subTest(options=options),self.assertRaises(self.base.Hold):
                self.open(**options)
        wrong_desk = self.root / "other-sample" / "desk"
        wrong_desk.mkdir(parents=True)
        with self.assertRaises(self.base.Hold):
            self.open({**self.binding,"desk_root":str(wrong_desk)})
        bridge = self.open()
        self.assertEqual(self.response(bridge,"/observations.json")[0],200)
        (self.desk / "inbox/000002").mkdir()
        self.assert_held(bridge)

    def test_monitor_restart_alone_disables_old_binding_even_before_a_new_run(self):
        bridge = self.open()
        self.assertEqual(self.response(bridge,"/observations.json")[0],200)
        self.beat(monitor="separate-native-monitor")
        self.assert_held(bridge)
        rebound = self.open({**self.binding,"monitor_instance":"separate-native-monitor"})
        self.assertEqual(self.response(rebound,"/observations.json")[0],200)
        self.assertNotEqual(rebound.scope,bridge.scope)
        self.assertEqual(self.response(rebound,"/work-artifacts/000001/input")[2],self.order)


class EmailResultAcceptance(GuidedPackageFixture, unittest.TestCase):
    def setUp(self):
        self.prepare("email")

    def test_work_completion_and_report_require_the_original_email_reply_receipt(self):
        bridge = self.open()
        self.assert_held(bridge)
        receipt = self.desk / "records/inbox-replies/000001.json"
        witness = {"item":"000001","state":"accepted","outgoing_message_id":self.outgoing,"thread":"<another-input@agentware.test>"}
        json_file(receipt,witness)
        self.assert_held(bridge)
        json_file(receipt,{**witness,"thread":self.message})
        code, _, raw = self.response(bridge,"/observations.json")
        self.assertEqual(code,200)
        data = json.loads(raw)
        self.assertEqual(data["packets"][-1]["facts"]["completed"],["000001"])
        self.assertTrue(data["workRecords"][0]["complete"])
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/output")[2],REPORT)
        json_file(receipt,witness)
        self.assert_held(bridge)


class RecoveredViewerAcceptance(GuidedPackageFixture, unittest.TestCase):
    def setUp(self):
        self.prepare("drop", close=False)
        self.order_id = "000001"
        self.prior, self.turn = "native-completed-before-recovery", "native-current-recovered-order"
        self.offer_key = f"wake:worker:order:{self.order_id}:{self.epoch}"
        self.reoffer_key = f"{self.offer_key}:unclaimed-reoffer:{self.prior}"
        self.prior_receipt = "monitor-0e4abdf4-fbd2-4452-800b-ecd87dd4e132"
        self.new_receipt = "monitor-a29ba1c1-e3a4-4fd5-9784-64077924c16a"
        self.ledger = {"version":1, "started_turns":{"worker":self.turn}, "actions":{}}
        self.native = deepcopy(self.roles)
        self.native["receipts"] = {}
        for key, receipt, turn, submission, attempt, state in (
            (self.offer_key,self.prior_receipt,self.prior,"previous-native-submission",0,"consumed"),
            (self.reoffer_key,self.new_receipt,self.turn,"recovered-native-submission",1,"started"),
        ):
            entry = {"kind":"wake","role":"worker","order":self.order_id,"receipt_key":receipt,
                     "outcome":"started","turn_id":turn,"submission_id":submission,"order_attempt":attempt,
                     "order_owner_epoch":self.epoch,"order_revision":self.epoch}
            if attempt == 0:
                entry["order_result"] = "unclaimed-read-only-once"
            else:
                entry["covered_turn"] = self.prior
            self.ledger["actions"][key] = entry
            self.native["receipts"][receipt] = {"sender":"monitor","role":"worker","method":"turn/start",
                                           "identity_source":"native-client-submit","state":state,
                                           "turn_id":turn,"submission_id":submission}
        self.status, _ = read_object(self.desk / "monitor-status.json")
        self.status["roles"]["worker"].update(status="active", active_turn=self.turn, approval_open=False,
            last_turn={"id":self.turn,"status":"inProgress"}, open_requests=[], unverified_turns=[])
        self.witness()

    def witness(self, *, ledger=None, native=None, status=None):
        json_file(self.desk / "monitor.json", self.ledger if ledger is None else ledger)
        json_file(self.desk / "native-roles.json", self.native if native is None else native)
        json_file(self.desk / "monitor-status.json", self.status if status is None else status)

    def assert_phase(self, bridge, expected):
        code, _, raw = self.response(bridge, "/observations.json")
        self.assertEqual(code,200)
        payload = json.loads(raw)
        facts = payload["packets"][-1]["facts"]
        self.assertEqual(facts["activity"]["phase"],expected)
        self.assertFalse(facts["completed"])
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/output")[0],404)
        return payload

    def test_exact_recovered_turn_goes_idle_assigned_working_then_signed_stop(self):
        bridge = self.open()
        self.assert_phase(bridge,"idle")  # native receipt exists; no Worker admission yet
        self.store.admit("active-stock", {"fixture":"stock order"}, order_id=self.order_id)
        self.witness(native={**self.native,"receipts":{self.prior_receipt:self.native["receipts"][self.prior_receipt]}})
        self.assert_phase(bridge,"assigned")  # task admitted; no matching new native start receipt
        self.witness()
        working = self.assert_phase(bridge,"working")
        self.assertEqual(working["expiresAt"],self.base.timestamp(
            int(self.status["at"]*1000)+self.base.MONITOR_FRESH_MS))
        self.assertEqual(self.response(bridge,"/work-artifacts/000001/input")[2],self.order)
        self.control("stop",self.epoch)
        self.assert_phase(bridge,"stopped.owner")

    def test_bad_or_ambiguous_recovery_evidence_remains_assigned(self):
        self.store.admit("active-stock", {"fixture":"stock order"}, order_id=self.order_id)
        bridge = self.open()
        # A partial or cross-linked local read is allowed to stay assigned, never to imply motion.
        corrupt = (
            ("ledger",self.offer_key,"order_result","unclaimed"),
            ("ledger",self.offer_key,"order_attempt",1),
            ("ledger",self.reoffer_key,"order_attempt",True),
            ("ledger",self.reoffer_key,"covered_turn","different-prior"),
            ("ledger",self.reoffer_key,"order", "000002"),
            ("ledger",self.reoffer_key,"order_owner_epoch",self.epoch+1),
            ("ledger",self.reoffer_key,"order_revision",self.epoch+1),
            ("ledger",self.reoffer_key,"turn_id","some-other-current-turn"),
            ("ledger",self.reoffer_key,"receipt_key",self.prior_receipt),
            ("ledger",self.reoffer_key,"submission_id","unknown-submission"),
            ("native",self.prior_receipt,"state","started"),
            ("native",self.prior_receipt,"turn_id","foreign-prior-turn"),
            ("native",self.new_receipt,"identity_source","unknown-origin"),
            ("native",self.new_receipt,"state","unknown"),
            ("native",self.new_receipt,"submission_id","foreign-submission"),
        )
        for owner, key, field, value in corrupt:
            with self.subTest(owner=owner,key=key,field=field):
                ledger, native = deepcopy(self.ledger), deepcopy(self.native)
                (ledger["actions"] if owner=="ledger" else native["receipts"])[key][field] = value
                self.witness(ledger=ledger,native=native)
                self.assert_phase(bridge,"assigned")
        ledger = deepcopy(self.ledger)
        ledger["actions"][self.offer_key+":retry:another-turn"] = deepcopy(ledger["actions"][self.reoffer_key])
        self.witness(ledger=ledger)
        self.assert_phase(bridge,"assigned")

    def test_foreign_worker_or_stale_monitor_do_not_continue_motion(self):
        self.store.admit("active-stock", {"fixture":"stock order"}, order_id=self.order_id)
        bridge = self.open()
        self.assert_phase(bridge,"working")
        status = deepcopy(self.status)
        status["roles"]["worker"]["thread_id"] = "unrelated-worker"
        self.witness(status=status)
        self.assert_held(bridge)
        self.witness()
        self.ns += (self.base.MONITOR_FRESH_MS+1)*1_000_000
        self.assert_held(bridge)


if __name__ == "__main__":
    unittest.main()
