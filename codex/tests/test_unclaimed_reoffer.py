"""Disposable fixtures for the recovered read-only Worker order. No app, mail, or native turns."""
from pathlib import Path
import tempfile
from threading import RLock
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ethos import inbox
from ethos.monitor import Monitor
from ethos.native import NativeRoles
from ethos.owner import OwnerAuthority
from ethos.runtime import Desk


def role_view(name):
    return {"thread_id": name, "status": "idle", "approval_open": False,
            "queue_id": None, "queue_supported": True, "last_turn": None,
            "last_substantive_at": None, "completed_tool_count": 0}


class NativeReadOnlyProofTests(unittest.TestCase):
    def test_exact_latest_native_input_and_known_unscoped_read_only_items(self):
        items = [{"type": "userMessage", "clientId": "input"},
                 {"type": "dynamicToolCall", "tool": "ethos_read", "status": "completed"},
                 {"type": "agentMessage", "text": "Not yet claimed"}]
        turn = {"id": "t2", "status": "completed", "items": items}
        thread = {"id": "worker", "projectId": "fixture-project", "cwd": "fixture", "turns": [turn]}
        response = {"thread": thread}
        native = SimpleNamespace(sessions={"worker": {"id": "worker"}}, _role_locks={"worker": RLock()},
                                 server=SimpleNamespace(request=lambda *a, **k: response),
                                 project_id="fixture-project", repo="fixture", _same_path=lambda a, b: a == b)

        def verify():
            return NativeRoles.completed_read_only_turn(native, "worker", "t2", "input")

        self.assertTrue(verify())
        for bad in [None, {"type": "dynamicToolCall", "tool": "ethos_write", "status": "failed"},
                    {"type": "commandExecution", "status": "completed"},
                    {"type": "dynamicToolCall", "tool": "ethos_read", "namespace": "unverified", "status": "completed"},
                    {"type": "dynamicToolCall", "tool": "ethos_read", "status": "inProgress"},
                    {"type": "userMessage", "clientId": "input"},
                    {"type": "mcpToolCall", "tool": "ethos_read"}]:
            with self.subTest(item=bad):
                items.append(bad)
                self.assertFalse(verify())
                items.pop()
        response["nextCursor"] = "opaque-page"
        self.assertFalse(verify())
        response.pop("nextCursor")
        thread["turns"].append({"id": "newer", "status": "completed", "items": []})
        self.assertFalse(verify())


class DeskReofferTests(unittest.TestCase):
    def setUp(self):
        temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.runtime = temp / "desk"
        self.runtime.mkdir()
        self.authority = OwnerAuthority.initialize(self.runtime, temp / "fixture-owner.key")
        self.desk = Desk(Path(__file__).resolve().parents[1], self.runtime, "unused", "fixture-project",
                         1, self.authority)
        self.desk._load()
        self.desk.native_ready = True
        self.desk.monitor_instance = "fixture"
        self.views = {name: role_view(name) for name in ("worker", "intake", "director", "continuity")}
        self.receipts, self.results, self.sends = {}, {}, []
        self.before_delivery, self.read_proof, self.uncertain_delivery = None, True, False
        self.clock = 1000
        self.enterContext(patch("ethos.monitor.time.time", side_effect=lambda: self.clock))
        self.enterContext(patch("ethos.inbox._read_url", return_value=b'{"messages":[],"total":0}'))
        self.desk.native = SimpleNamespace(
            views=self.views, receipts=self.receipts, refresh=self.views.__getitem__,
            submission_hold=lambda role, **kwargs: None, owner_interrupted=lambda role, turn: False,
            turn_status=lambda role, turn: self.results.get((role, turn)), approval_requests=lambda role: [],
            unverified_turns=lambda role: [], submit=self.native_submit, completed_read_only_turn=self.verify)
        self.control("start", 0)

    def control(self, action, revision):
        payload = {"action": action, "reason": "Disposable fixture", "owner_revision": revision}
        if action == "start":
            payload.update(objective="Check stock receiving", mode="rolling")
        command = f"fixture-{action}-{revision}"
        return self.authority.apply_run_control(self.desk.state, command, self.authority.sign(command, payload))

    def verify(self, role, turn, submission):
        return self.read_proof and (role, turn, submission) == ("worker", "turn-1", "input-turn-1")

    def observe(self, role, turn, status):
        self.results[role, turn] = status
        self.views[role].update(status="active" if status == "inProgress" else "idle",
                                last_turn={"id": turn, "status": status})

    def native_submit(self, role, message, key, *, sender, queue_id, admit_check, require_idle):
        self.assertTrue(require_idle)
        turn = f"turn-{len(self.sends) + 1}"
        receipt = {"role": role, "sender": sender, "state": "intent", "method": "turn/start",
                   "identity_source": "native-client-submit", "queue_id": queue_id,
                   "submission_id": f"input-{turn}", "turn_id": None}
        self.receipts[key] = receipt
        if self.before_delivery is not None:
            self.before_delivery()
        if not admit_check():
            receipt["state"] = "refused"
            return receipt
        self.assertEqual(self.views[role]["status"], "idle")
        self.sends.append((role, message, key))
        if self.uncertain_delivery:
            receipt["state"] = "unknown"
            return receipt
        receipt.update(state="started", turn_id=turn)
        self.observe(role, turn, "inProgress")
        return receipt

    def submit_stock_order(self):
        drop = self.runtime / "desk-drop" / "one-synthetic-item"
        drop.mkdir()
        (drop / "ticket.txt").write_text("One disposable sample.", encoding="utf-8")
        number, = inbox.collect_once(self.runtime, "http://127.0.0.1:8025")
        self.desk.role_tool("intake", "ethos_write", {
            "path": f"runtime/work-orders/{number}/order.md",
            "content": "Work requested: yes\nDeliverable: record a synthetic check\nEND OF ORDER\n",
        })
        self.desk.role_tool("intake", "ethos_intake_send", {"order": number})
        inbox.collect_once(self.runtime, "http://127.0.0.1:8025")
        self.desk.tick()
        role, wake, key = self.sends[-1]
        self.assertEqual(role, "worker")
        self.assertIn(f"NEW, UNCLAIMED order {number}", wake)
        self.assertIn("Intake finished the paperwork only", wake)
        return number, self.receipts[key]

    def finish_last(self):
        role, _, key = self.sends[-1]
        receipt = self.receipts[key]
        receipt["state"] = "consumed"
        self.observe(role, receipt["turn_id"], "completed")
        self.desk.reconcile_monitor()

    def certify_first(self):
        order, _ = self.submit_stock_order()
        self.finish_last()
        self.desk.tick()
        self.assertEqual(len(self.sends), 1)
        self.desk.monitor = Monitor(self.runtime)
        run = self.desk.state.read()["run"]
        base = self.desk.monitor.order_key(order, run)
        entry = self.desk.monitor.state["actions"][base]
        self.assertEqual(entry["order_result"], "unclaimed-read-only-once")
        self.assertEqual(entry["retry_at"], 1008)
        self.assertEqual(run["generation"], entry["order_revision"])
        return order, base

    def test_intent_keeps_exact_order_in_final_selection_and_never_delivers_a_third_wake_for_it(self):
        order, base = self.certify_first()
        self.clock = 1007
        self.desk.tick()
        self.assertEqual(len(self.sends), 1)
        self.clock = 1008
        self.desk.tick()
        self.assertEqual(len(self.sends), 2)
        retry_key = base + ":unclaimed-reoffer:turn-1"
        retry = self.desk.monitor.state["actions"][retry_key]
        self.assertEqual((retry["order_attempt"], retry["covered_turn"]), (1, "turn-1"))
        self.assertEqual(retry["receipt_key"], self.sends[-1][2])
        self.assertEqual(retry["order_revision"], self.desk.monitor.state["actions"][base]["order_revision"])
        claimed = self.desk.role_tool("worker", "ethos_admit",
                                      {"task_id": "exact-order", "scope": "Synthetic check", "order_id": order})
        self.assertEqual(claimed["task"]["order_id"], order)
        self.finish_last()
        self.desk.monitor = Monitor(self.runtime)
        self.desk.tick()
        self.assertEqual(sum(f"NEW, UNCLAIMED order {order}" in s[1] for s in self.sends), 2)

    def test_stop_after_intent_prevents_native_delivery_and_survives_reload(self):
        order, base = self.certify_first()
        self.before_delivery = lambda: self.control("stop", self.desk.state.read()["run"]["owner_run_generation"])
        self.clock = 1009
        self.desk.tick()
        self.assertTrue(self.desk.state.read()["run"]["owner_stop"])
        self.assertEqual(self.desk.monitor.state["actions"][base + ":unclaimed-reoffer:turn-1"]["outcome"], "refused")
        self.assertEqual(len(self.sends), 1)
        self.desk.monitor = Monitor(self.runtime)
        self.desk.tick()
        self.assertEqual(len(self.sends), 1)

    def test_latest_native_read_only_proof_has_to_still_hold_after_intent(self):
        _, base = self.certify_first()

        def lose_proof():
            self.read_proof = False

        self.before_delivery = lose_proof
        self.clock = 1009
        self.desk.tick()
        key = base + ":unclaimed-reoffer:turn-1"
        self.assertEqual(self.desk.monitor.state["actions"][key]["outcome"], "refused")
        self.assertEqual(len(self.sends), 1)
        self.read_proof = True
        self.before_delivery = None
        self.desk.monitor = Monitor(self.runtime)
        self.desk.tick()
        self.assertEqual(self.desk.monitor.state["actions"][key]["attempts"], 1)

    def test_existing_ambiguous_receipt_blocks_reoffer_at_final_gate(self):
        order, base = self.certify_first()
        reply = self.runtime / "records" / "inbox-replies" / (order + ".json")

        def pending_reply():
            reply.parent.mkdir(parents=True, exist_ok=True)
            reply.write_text('{"state":"uncertain"}', encoding="utf-8")

        self.before_delivery = pending_reply
        self.clock = 1009
        self.desk.tick()
        self.assertEqual(self.desk.monitor.state["actions"][base + ":unclaimed-reoffer:turn-1"]["outcome"], "refused")
        self.assertEqual(len(self.sends), 1)

    def test_original_receipt_requires_native_start_and_authenticated_submit(self):
        order, receipt = self.submit_stock_order()
        receipt["identity_source"] = "unknown"
        receipt["method"] = "turn/steer"
        self.finish_last()
        self.desk.tick()
        base = self.desk.monitor.order_key(order, self.desk.state.read()["run"])
        self.assertEqual(self.desk.monitor.state["actions"][base]["order_result"], "unclaimed")
        self.assertFalse(any(":unclaimed-reoffer:" in key for key in self.desk.monitor.state["actions"]))

    def test_uncertain_reoffer_delivery_is_never_repeated_after_reload(self):
        _, base = self.certify_first()
        self.uncertain_delivery = True
        self.clock = 1009
        self.desk.tick()
        key = base + ":unclaimed-reoffer:turn-1"
        self.assertEqual(len(self.sends), 2)
        self.assertEqual(self.desk.monitor.state["actions"][key]["outcome"], "unknown")
        self.uncertain_delivery = False
        self.clock = 2000
        self.desk.monitor = Monitor(self.runtime)
        self.desk.tick()
        self.assertEqual(len(self.sends), 2)
        self.assertEqual(self.desk.monitor.state["actions"][key]["attempts"], 1)


if __name__ == "__main__":
    unittest.main()
