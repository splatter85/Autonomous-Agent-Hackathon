"""Read-only live animation adapter for an attested, isolated Codex judge desk."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import sys
import threading
import math
from http.server import ThreadingHTTPServer

ITEM = re.compile(r"[0-9]{6}\Z")
REPORT = re.compile(r"(?<![\w./-])(?:runtime/)?(output/[A-Za-z0-9_-]{1,100}\.(?:json|md|txt|csv))(?![\w/-]|\.[\w.])")
MAX_ITEMS = 256
MAX_PACKETS = 32

def make_bridge(base):
    class LiveBridge(base.Bridge):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.observation_lock = threading.Lock()
            self.captures = {}
            self.claimed = set()
            self.packets = []
            self.facts = None
            self.seq = 0

        def read_captures(self):
            found = {}
            for folder in ("inbox", "originals", "no-work"):
                directory = base.ordinary(self.desk / folder)
                for path in directory.iterdir():
                    if not ITEM.fullmatch(path.name) or not path.is_dir():
                        continue
                    item = path.name
                    try:
                        data, _ = base.read_object(path / "metadata.json")
                    except FileNotFoundError:
                        continue
                    stamp = base.recorded_utc(data.get("received_utc"))
                    source = data.get("source")
                    if (source not in ("mailpit", "desk-drop") or not stamp
                            or data.get("number", item) != item):
                        continue
                    capture = {"source": source, "receivedAt": stamp}
                    identity = data.get("message_id") if source == "mailpit" else None
                    pair = (capture, identity)
                    if item in found and found[item] != pair:
                        raise base.Hold("Conflicting original capture")
                    found[item] = pair
                    if len(found) > MAX_ITEMS:
                        raise base.Hold("This is a bounded judge desk")
            for item, pair in found.items():
                if item in self.captures and self.captures[item] != pair:
                    raise base.Hold("Original capture changed")
            # Intake can move the same capture between folders during a poll.
            return self.captures | found

        def read_order(self, item):
            try:
                data = base.read_bytes(self.desk / "work-orders" / item / "order.md", 128_000)
                lines = data.decode("utf-8-sig").splitlines()
                return lines if lines[:1] == ["Work requested: yes"] and lines[-1:] == ["END OF ORDER"] else None
            except FileNotFoundError:
                return None

        def working_until(self, order, now_ms):
            expiry = super().working_until(order, now_ms)
            if expiry is not None:
                return expiry
            # A resumed worker can receive a general Continue wake and then claim
            # a ready order during that same native turn. Join that turn to its
            # signed epoch, native submit receipt, and the exact active order.
            try:
                status, _ = base.read_object(self.desk / "monitor-status.json")
                ledger, _ = base.read_object(self.desk / "monitor.json")
                native, _ = base.read_object(self.desk / "native-roles.json")
                state, _ = base.read_object(self.desk / "current-objectives.json")
            except (OSError, ValueError):
                return None
            task, run = state.get("task"), state.get("run", {})
            roles = status.get("roles", {})
            worker = roles.get("worker", {})
            observed_at = status.get("at")
            turn = worker.get("active_turn")
            if (not isinstance(task, dict) or task.get("order_id") != order or task.get("state") != "active"
                    or run.get("owner_run_generation") != self.epoch or run.get("on") is not True
                    or run.get("owner_stop") is not False or not self.read_order(order)
                    or status.get("monitor_instance") != self.monitor_instance or status.get("phase") != "running"
                    or status.get("explicit_run_required") is not False or status.get("problem") is not None
                    or type(observed_at) not in (int, float) or not math.isfinite(observed_at)
                    or not (now_ms - base.MONITOR_FRESH_MS) / 1000 < observed_at <= now_ms / 1000
                    or worker.get("thread_id") != self.worker or worker.get("status") != "active"
                    or worker.get("approval_open") is not False or worker.get("open_requests") != []
                    or worker.get("unverified_turns") or not isinstance(turn, str) or not base.IDENT.fullmatch(turn)
                    or worker.get("last_turn") != {"id": turn, "status": "inProgress"}
                    or ledger.get("version") != 1 or ledger.get("started_turns", {}).get("worker") != turn):
                return None
            actions = ledger.get("actions", {})
            matches = [action for key, action in actions.items()
                       if key.startswith("wake:worker:turn:") and isinstance(action, dict)
                       and action.get("kind") == "wake" and action.get("role") == "worker"
                       and not action.get("order") and action.get("turn_id") == turn
                       and action.get("outcome") == "started"
                       and action.get("recovery", {}).get("thread_id") == self.worker
                       and action.get("recovery", {}).get("owner_run") == self.epoch]
            if len(matches) != 1:
                return None
            action = matches[0]
            key, submission = action.get("receipt_key"), action.get("submission_id")
            if any(not isinstance(value, str) or not base.IDENT.fullmatch(value) for value in (key, submission)):
                return None
            receipt = native.get("receipts", {}).get(key, {})
            if (receipt.get("sender") != "monitor" or receipt.get("role") != "worker"
                    or receipt.get("identity_source") != "native-client-submit" or receipt.get("method") != "turn/start"
                    or receipt.get("state") not in ("started", "consumed") or receipt.get("turn_id") != turn
                    or receipt.get("submission_id") != submission):
                return None
            return int(observed_at * 1000) + base.MONITOR_FRESH_MS

        def completed(self, item, task, lines, capture):
            if not lines or not base.recorded_utc(task.get("closed_utc")):
                return False
            evidence = task.get("evidence")
            last = evidence[-1:] if isinstance(evidence, list) else []
            if last and isinstance(last[0], list):
                last = last[0]
            notes = "\n".join(note.replace("\\", "/") for note in last if isinstance(note, str))
            order = "\n".join(lines)
            candidates = set(REPORT.findall(notes)) & set(REPORT.findall(order))
            present = 0
            for name in candidates:
                try:
                    present += bool(base.read_bytes(self.desk / name, 1_000_000))
                except FileNotFoundError:
                    continue
            if present != 1:
                return False
            if capture[0]["source"] == "desk-drop":
                return True
            # For the judge email, completion requires the recorded reply, not just a closed objective.
            try:
                reply, _ = base.read_object(self.desk / "records" / "inbox-replies" / (item + ".json"))
            except FileNotFoundError:
                return False
            outgoing = reply.get("outgoing_message_id")
            return (reply.get("item") == item and reply.get("state") == "accepted"
                    and isinstance(outgoing, str) and outgoing in notes and bool(capture[1])
                    and reply.get("thread") == capture[1])

        def publication(self):
            with self.observation_lock:
                data = json.loads(super().publication())
                state, raw = self.current_source()
                if hashlib.sha256(raw).hexdigest() != self.last_digest:
                    raise base.Hold("Native state changed during projection")
                captures = self.read_captures()
                orders = {item: self.read_order(item) for item in captures}
                closed = {}
                for task in state["closed"]:
                    item = task.get("order_id") if isinstance(task, dict) else None
                    if isinstance(item, str) and item in captures and task.get("state") == "closed":
                        if item in closed:
                            raise base.Hold("Ambiguous closed order")
                        closed[item] = task
                completed = sorted(item for item, task in closed.items()
                                   if self.completed(item, task, orders[item], captures[item]))
                facts = data["packets"][-1]["facts"]
                run = state["run"]
                if run["owner_stop"]:
                    facts["activity"] = {"phase": "stopped.owner", "item": None}
                elif "activity" not in facts:
                    # In rolling mode a Worker can turn its own work off between
                    # orders while Intake stays on. This is not an owner STOP,
                    # and must not cut off the already-proven outbound animation.
                    idle_between_orders = run.get("intake_on") is True and run.get("by") == "worker"
                    facts["activity"] = {"phase": "idle" if run["on"] or idle_between_orders else "stopped", "item": None}
                active = facts["activity"].get("item")
                claimed = self.claimed | ({active} if active and facts["activity"]["phase"] == "working" else set())
                # An assigned objective alone does not mean the robot picked up the sheet.
                # Keep it in the tray until verified native work and never requeue it on a heartbeat.
                facts.update(received=sorted(captures), completed=completed,
                             workerQueue={"queueId": self.scope["queue"], "pending": [
                                 {"submission": item, "item": item, "revision": 1}
                                 for item in sorted(orders) if orders[item] and item not in closed and item not in claimed]})
                if raw != base.read_bytes(self.desk / "current-objectives.json") or not self.binding_matches():
                    raise base.Hold("Native state changed during capture or output readback")
                if self.facts is not None and not set(self.facts["completed"]) <= set(completed):
                    raise base.Hold("Previously verified completion proof is no longer available")
                if facts != self.facts:
                    if self.facts is not None:
                        for item in sorted(set(captures) - set(self.captures)):
                            self.seq += 1
                            self.packets.append({"kind": "event", "seq": self.seq, "type": "received",
                                                 "item": item, "capture": captures[item][0]})
                    self.seq += 1
                    self.packets.append({"kind": "snapshot", "seq": self.seq, "facts": facts})
                    while len(self.packets) > MAX_PACKETS:
                        index = next(i for i, packet in enumerate(self.packets[1:], 1)
                                     if packet["kind"] == "snapshot")
                        self.packets = self.packets[index:]
                    self.facts = copy.deepcopy(facts)
                self.captures = captures
                self.claimed = claimed
                data.update(packets=self.packets, recheckpoint=True)
                return json.dumps(data, separators=(",", ":")).encode()

    return LiveBridge


def sealed_viewer(base, package, digest):
    package = base.ordinary(package.resolve(strict=True))
    data, raw = base.read_object(package / "contest-release.json")
    commit = data.get("sourceCommit")
    viewer_digest = data.get("viewerManifestSha256")
    if (not base.HASH.fullmatch(digest) or hashlib.sha256(raw).hexdigest() != digest
            or data.get("profile") != "agentdesk.contest-release.v1"
            or not isinstance(commit, str) or not base.COMMIT.fullmatch(commit)
            or not isinstance(viewer_digest, str) or not base.HASH.fullmatch(viewer_digest)):
        raise base.Hold("Contest package manifest does not match its pin")

    class SealedViewer(base.CurrentViewer):
        def current(self):
            return self.release("visualizer", viewer_digest)

        def release(self, name, requested_digest):
            if (name, requested_digest) != ("visualizer", viewer_digest):
                raise base.Hold("Only the sealed contest Viewer can be served")
            selected = super().release(name, requested_digest)
            if selected[1]["sourceCommit"] != commit:
                raise base.Hold("Contest and Viewer pins differ")
            return selected

        def response(self, path, source_config=None, shared_music=None):
            # Do not substitute this computer's local music for the shipped configuration.
            return super().response(path, source_config=source_config)

    viewer = SealedViewer(package)
    viewer.current()
    return viewer


def branded_handler(base, bridge, package=None):
    upstream = base.handler_for(bridge)
    icon = None
    if package:
        manifest, _ = base.read_object(package / "contest-release.json")
        expected = manifest.get("files", {}).get("tools/desk.ico", {})
        raw = base.read_bytes(package / "tools" / "desk.ico", 1_000_000)
        if (expected.get("bytes") != len(raw)
                or expected.get("sha256") != hashlib.sha256(raw).hexdigest()
                or not raw.startswith(b"\x00\x00\x01\x00")):
            raise base.Hold("The packaged briefcase icon differs from its pin")
        icon = raw

    class Handler(upstream):
        def do_GET(self):
            if self.path != "/favicon.ico" or icon is None:
                return super().do_GET()
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                self.send_error(421)
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/x-icon")
            self.send_header("Content-Length", str(len(icon)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(icon)

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex-source", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--binding-sha256", required=True)
    parser.add_argument("--candidate-commit", required=True)
    viewer = parser.add_mutually_exclusive_group(required=True)
    viewer.add_argument("--viewer-current", type=Path)
    viewer.add_argument("--package", type=Path, help="Serve the Viewer directly from this sealed contest package")
    parser.add_argument("--package-sha256", help="Digest of contest-release.json inside --package")
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    if not (1 <= args.port <= 65535):
        parser.error("Expected an explicit local port")
    if bool(args.package) != bool(args.package_sha256):
        parser.error("--package and --package-sha256 must be used together")
    # Load only the pinned, clean bridge from the trusted Codex checkout.
    import subprocess
    def git(*argv):
        return subprocess.check_output(["git", "-C", str(args.codex_source), *argv])
    if (git("rev-parse", "HEAD").decode().strip() != args.candidate_commit
            or git("status", "--porcelain", "--untracked-files=no")):
        parser.error("The Codex bridge checkout does not match the clean expected pin")
    external_bridge = args.codex_source / "tools" / "codex_av20_bridge.py"
    if not external_bridge.is_file() or not git("ls-files", "--", "tools/codex_av20_bridge.py"):
        parser.error("The pinned checkout does not contain its own Codex bridge")
    sys.path.insert(0, str(args.codex_source / "tools"))
    import codex_av20_bridge as base
    if Path(base.__file__).resolve() != external_bridge.resolve():
        parser.error("The Codex bridge did not load from the pinned checkout")
    latest = (sealed_viewer(base, args.package, args.package_sha256)
              if args.package else base.CurrentViewer(args.viewer_current))
    bridge = make_bridge(base)(args.binding, args.binding_sha256, args.candidate_commit,
                               latest.root, latest=latest)
    if bridge.repo != base.ordinary(args.codex_source):
        parser.error("The binding must identify the same verified Codex checkout")
    with ThreadingHTTPServer(("127.0.0.1", args.port), branded_handler(base, bridge, args.package)) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
