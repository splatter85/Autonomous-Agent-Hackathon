import hashlib
import json
from pathlib import Path
import tempfile
import threading
import unittest
from types import SimpleNamespace

from codex_desk_live import make_bridge


class StubBridge:
    def __init__(self, desk):
        self.desk = desk
        self.scope = {"queue": "receiving"}
        self.lock = threading.Lock()
        self.last_digest = None

    def current_source(self):
        raw = (self.desk / "current-objectives.json").read_bytes()
        return json.loads(raw), raw

    def binding_matches(self):
        return True

    def publication(self, *, project=None):
        with self.lock:
            _, raw = self.current_source()
            digest = hashlib.sha256(raw).hexdigest()
            data = {"packets": [{"facts": {}}], "workRecords": []}
            body = json.dumps(data).encode("utf-8") if project is None else project(data, digest)
            self.last_digest = digest
            return body


BASE = SimpleNamespace(Bridge=StubBridge, Hold=ValueError,
                       ordinary=lambda p: p.resolve(strict=True),
                       read_bytes=lambda path, limit=0: path.read_bytes(),
                       read_object=lambda p: (json.loads(p.read_bytes()), p.read_bytes()),
                       recorded_utc=lambda value: value)


class CodexAnimationTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.desk = Path(temp.name)
        for folder in ("inbox", "originals", "no-work", "work-orders", "output", "records/inbox-replies"):
            (self.desk / folder).mkdir(parents=True)
        self.bridge = make_bridge(BASE)(self.desk)
        self.state()

    def put(self, name, value):
        path = self.desk / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value) if isinstance(value, dict) else value, encoding="utf-8")

    def state(self, closed=(), stopped=False):
        self.put("current-objectives.json", {"closed": closed, "run": {"on": not stopped, "owner_stop": stopped}})

    def packets(self):
        return json.loads(self.bridge.publication())["packets"]

    def capture(self, folder="inbox", source="mailpit"):
        self.put(folder + "/000001/metadata.json", {"source": source, "received_utc": "2026-11-30T12:00:02Z",
                                                    "message_id": "<incoming@agentware.test>"})

    def test_later_capture_plays_once_across_heartbeat_and_archive(self):
        self.assertEqual(len(self.packets()), 1)
        self.capture()
        packets = self.packets()
        self.assertEqual(packets[1], {"kind": "event", "seq": 2, "type": "received", "item": "000001",
                                      "capture": {"source": "mailpit", "receivedAt": "2026-11-30T12:00:02Z"}})
        (self.desk / "inbox/000001").rename(self.desk / "originals/000001")
        self.assertEqual(self.packets(), packets)
        cold = make_bridge(BASE)(self.desk)
        self.assertEqual([p["kind"] for p in json.loads(cold.publication())["packets"]], ["snapshot"])

    def test_dispatch_requires_order_report_and_matching_accepted_reply(self):
        self.packets()
        self.capture()
        self.put("work-orders/000001/order.md", "Work requested: yes\nWrite runtime/output/report.json\nEND OF ORDER")
        self.assertEqual(self.packets()[-1]["facts"]["workerQueue"]["pending"][0]["item"], "000001")
        self.state([{"order_id": "000001", "state": "closed", "closed_utc": "2026-11-30T12:01:00Z",
                     "evidence": [["Saved runtime/output/report.json.", "Sent <outgoing@agentware.test>"]]}])
        self.assertEqual(self.packets()[-1]["facts"]["completed"], [])
        self.put("output/report.json", {"worked": True})
        reply = {"item": "000001", "state": "accepted", "outgoing_message_id": "<outgoing@agentware.test>",
                 "thread": "<unrelated@agentware.test>"}
        self.put("records/inbox-replies/000001.json", reply)
        self.assertEqual(self.packets()[-1]["facts"]["completed"], [])
        reply["thread"] = "<incoming@agentware.test>"
        self.put("records/inbox-replies/000001.json", reply)
        self.assertEqual(self.packets()[-1]["facts"]["completed"], ["000001"])
        self.state([], stopped=True)
        with self.assertRaises(ValueError):
            self.packets()

    def test_owner_stop_publishes_stop_for_the_viewer(self):
        self.state(stopped=True)
        self.assertEqual(self.packets()[-1]["facts"]["activity"], {"phase": "stopped.owner", "item": None})


if __name__ == "__main__":
    unittest.main()
