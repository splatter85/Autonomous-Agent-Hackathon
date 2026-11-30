"""Read-only preservation checks for the isolated Package G follow-up."""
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
    parser.add_argument("--baseline", default="549cf6dfe5836e69bce1c2f53b00c274fa135f1d")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    before = block(git(root, "show", args.baseline + ":docs/WORK_ITEMS.md").decode("utf-8-sig"), "tokenslang-board")
    after = block((root / "docs/WORK_ITEMS.md").read_text(encoding="utf-8-sig"), "tokenslang-board")
    old = {item["id"]: item for item in before["items"]}
    new = {item["id"]: item for item in after["items"]}
    allowed = {"agent-visualizer-polish-g"} | {"agent-visualizer-polish-g-g" + str(i) for i in range(1, 8)}
    differences = [key for key, value in old.items() if new.get(key) != value]
    additions = set(new) - set(old)
    prefix_preserved = [item["id"] for item in after["items"][:len(old)]] == list(old)
    old_order = json.loads(git(root, "show", args.baseline + ":eutonos.work.json"))
    new_order = json.loads((root / "eutonos.work.json").read_bytes())
    stripped_order = dict(new_order)
    for lane in ("current", "next"):
        stripped_order[lane] = [entry for entry in new_order[lane] if entry != "agent-visualizer-polish-g"]
    order_preserved = stripped_order == old_order
    before_work = block(git(root, "show", args.baseline + ":WORK.md").decode("utf-8-sig"), "tokenslang-work")
    after_work = block((root / "WORK.md").read_text(encoding="utf-8-sig"), "tokenslang-work")
    protected = ["visualizer/prototype/" + name for name in (
        "observations.js", "observation-feed.mjs", "observation-source.json",
        "receiving-arrivals.mjs", "receiving-couriers.mjs", "receiving-delivery.mjs",
        "receiving-equipment.mjs", "sandbox-control.mjs")]
    ram = git(root, "ls-tree", "-r", "--name-only", args.baseline, "--", "RAM").decode().splitlines()
    assets = git(root, "ls-tree", "-r", "--name-only", args.baseline, "--", "visualizer/assets").decode().splitlines()
    files, changed = {}, []
    for name in protected + ram + assets:
        source = git(root, "show", args.baseline + ":" + name)
        actual = (root / name).read_bytes() if (root / name).is_file() else b""
        if Path(name).suffix in {".json", ".js", ".mjs", ".md"}:
            source, actual = (data.replace(b"\r\n", b"\n") for data in (source, actual))
        equal = source == actual
        files[name] = {"sha256": hashlib.sha256(actual).hexdigest(), "matches": equal}
        if not equal:
            changed.append(name)
    historical = git(root, "diff", "--name-only", args.baseline, "--", "visualizer/prototype/evidence/polish-f",
        "visualizer/prototype/evidence/polish-e", "visualizer/prototype/work-notes/polish-f-*").decode().splitlines()
    passed = not differences and additions == allowed and prefix_preserved and order_preserved and before_work == after_work and not changed and not historical
    result = {"passed": passed, "baseline": args.baseline, "head": git(root, "rev-parse", "HEAD").decode().strip(),
        "branch": git(root, "branch", "--show-current").decode().strip(), "protectedNativeRecords": len(old),
        "changedOldRecords": differences, "addedItems": sorted(additions), "oldRecordOrderPreserved": prefix_preserved,
        "oldSelectedTaskPreserved": before_work == after_work, "workOrderPreserved": order_preserved,
        "workOrderBefore": old_order, "workOrderAfter": new_order, "priorRam": len(ram), "priorArt": len(assets),
        "changedProtectedFiles": changed, "changedHistoricalEF": historical, "files": files}
    Path(args.out).write_bytes((json.dumps(result, indent=2) + "\n").encode("utf-8"))
    print(json.dumps({key: value for key, value in result.items() if key != "files"}))
    if not passed:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
