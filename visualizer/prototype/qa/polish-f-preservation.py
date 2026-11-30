"""Read-only final preservation checks for the isolated Package F continuation."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])

def block(text, fence):
    match = re.search(r"```" + re.escape(fence) + r"\s*\n(.*?)\n```", text, re.S)
    if not match:
        raise ValueError("Missing native block: " + fence)
    return json.loads(match.group(1))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", default="769ce0471a2e3a2acfc2e6ba23af1bf3c433e12c")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    board_path = "docs/WORK_ITEMS.md"
    before = block(git(root, "show", args.baseline + ":" + board_path).decode("utf-8-sig"), "tokenslang-board")
    after = block((root / board_path).read_text(encoding="utf-8-sig"), "tokenslang-board")
    before_items = {x["id"]: x for x in before["items"]}
    after_items = {x["id"]: x for x in after["items"]}
    allowed = {"agent-visualizer-polish-f"} | {"agent-visualizer-polish-f-f" + str(n) for n in range(3, 7)}
    differences = [key for key, value in before_items.items()
                   if key not in allowed and after_items.get(key) != value]
    added = sorted(set(after_items) - set(before_items))
    removed = sorted(set(before_items) - set(after_items))
    order_before = json.loads(git(root, "show", args.baseline + ":eutonos.work.json"))
    order_after = json.loads((root / "eutonos.work.json").read_bytes())
    completed_order = dict(order_before)
    for lane in ("current", "next"):
        completed_order[lane] = [entry for entry in order_before[lane]
                                 if entry != "agent-visualizer-polish-f"]
    order_preserved = order_after == order_before or (
        after_items["agent-visualizer-polish-f"]["status"] == "completed"
        and order_after == completed_order)
    preserved_files = ["visualizer/prototype/observations.js",
        "visualizer/prototype/observation-feed.mjs", "visualizer/prototype/observation-source.json",
        "visualizer/prototype/receiving-arrivals.mjs", "visualizer/prototype/receiving-couriers.mjs",
        "visualizer/prototype/receiving-delivery.mjs", "visualizer/prototype/receiving-equipment.mjs",
        "visualizer/prototype/sandbox-control.mjs"]
    base_ram = git(root, "ls-tree", "-r", "--name-only", args.baseline, "--", "RAM").decode().splitlines()
    base_assets = git(root, "ls-tree", "-r", "--name-only", args.baseline, "--", "visualizer/assets").decode().splitlines()
    hashes, changed = {}, []
    for name in preserved_files + base_ram + base_assets:
        baseline = git(root, "show", args.baseline + ":" + name)
        actual = (root / name).read_bytes() if (root / name).is_file() else b""
        # Tracked text checkout line endings are not source changes.
        text_file = Path(name).suffix in {".json", ".js", ".mjs", ".md"}
        if text_file:
            baseline = baseline.replace(b"\r\n", b"\n")
            actual = actual.replace(b"\r\n", b"\n")
        equal = actual == baseline
        hashes[name] = {"sha256": hashlib.sha256(actual).hexdigest(), "matches": equal}
        if not equal:
            changed.append(name)
    result = {"baseline": args.baseline, "head": git(root, "rev-parse", "HEAD").decode().strip(),
        "branch": git(root, "branch", "--show-current").decode().strip(),
        "nativeRecords": len(before_items), "preservedRecords": len(before_items) - len(allowed),
        "changedOutsideScope": differences, "addedItems": added, "removedItems": removed,
        "preservedPriorRam": len(base_ram), "preservedArtFiles": len(base_assets),
        "changedProtectedFiles": changed, "files": hashes,
        "workOrderPreserved": order_preserved, "workOrderBefore": order_before, "workOrderAfter": order_after,
        "passed": not (differences or added or removed or changed) and order_preserved}
    Path(args.out).write_bytes((json.dumps(result, indent=2) + "\n").encode("utf-8"))
    print(json.dumps({k:v for k,v in result.items() if k != "files"}))
    if not result["passed"]:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
