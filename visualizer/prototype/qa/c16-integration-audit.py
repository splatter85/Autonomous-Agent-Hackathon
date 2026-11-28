"""Read-only Git preservation audit for the C16 recovery."""
import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--root", required=True)
parser.add_argument("--base", default="32346030bf893853f12664da96d03e129ca949c9")
parser.add_argument("--candidate", default="HEAD")
parser.add_argument("--builder", required=True)
parser.add_argument("--out")
args = parser.parse_args()
root = Path(args.root)

def git(*parts, cwd=root, check=True):
    return subprocess.run(["git", "-C", str(cwd), *parts],
                          capture_output=True, check=check).stdout

def read_tree(ref, prefix):
    rows = git("ls-tree", "-r", ref, "--", prefix).decode().splitlines()
    return {line.split("\t", 1)[1]: line.split()[2] for line in rows}

def board(ref):
    text = git("show", ref + ":docs/WORK_ITEMS.md").decode("utf-8")
    match = re.search(r"```tokenslang-board\s*(.*?)\s*```", text, re.S)
    data = json.loads(match.group(1))
    return {str(row.get("id", row.get("work_id", ""))): row for row in data["items"]}

candidate = git("rev-parse", args.candidate).decode().strip()
base = git("rev-parse", args.base).decode().strip()
before = read_tree(base, "visualizer")
after = read_tree(candidate, "visualizer")
media_suffixes = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".wav", ".mp3", ".mp4", ".webm"}
old_media = {path: sha for path, sha in before.items()
             if Path(path).suffix.lower() in media_suffixes}
media_changed = [path for path, sha in old_media.items() if after.get(path) != sha]
setup_before = read_tree(base, "setup")
setup_after = read_tree(candidate, "setup")
old_board = board(base)
new_board = board(candidate)
unrelated = {key: value for key, value in old_board.items()
             if not key.startswith("agent-visualizer")}
unrelated_changed = [key for key, value in unrelated.items() if new_board.get(key) != value]
c13 = "50cc3a8f281e06c958e81cd330944593d553f878"
c13_preserved = subprocess.run(
    ["git", "-C", str(root), "merge-base", "--is-ancestor", c13, candidate],
    capture_output=True).returncode == 0
builder = Path(args.builder)
result = {
    "observedAt": datetime.now(timezone.utc).isoformat(),
    "base": base, "candidate": candidate,
    "candidateTree": git("rev-parse", candidate + "^{tree}").decode().strip(),
    "c13Commit": c13, "c13IsAncestor": c13_preserved,
    "existingMediaChecked": len(old_media), "changedExistingMedia": media_changed,
    "setupFilesChecked": len(setup_before), "setupTreeUnchanged": setup_before == setup_after,
    "unrelatedWorkItemsChecked": len(unrelated), "changedUnrelatedWorkItems": unrelated_changed,
    "changedPaths": git("diff", "--name-only", base, candidate).decode().splitlines(),
    "builder": {
        "path": str(builder),
        "head": git("rev-parse", "HEAD", cwd=builder).decode().strip(),
        "branch": git("branch", "--show-current", cwd=builder).decode().strip(),
        "status": git("status", "--short", cwd=builder).decode().splitlines(),
        "scope": "Read-only inventory; concurrent Builder changes are owned by the Builder."
    }
}
result["passed"] = (c13_preserved and not media_changed and setup_before == setup_after
                    and not unrelated_changed)
payload = json.dumps(result, indent=2) + "\n"
if args.out:
    Path(args.out).write_text(payload, encoding="utf-8")
print(json.dumps({key: value for key, value in result.items()
                  if key not in {"changedPaths", "builder"}}, indent=2))
raise SystemExit(0 if result["passed"] else 1)
