"""Run the C19 unit/integration suite with immutable output and exact source pins."""
import argparse, datetime, hashlib, json, pathlib, subprocess, re
ROOT = pathlib.Path(__file__).resolve().parents[3]
PROTO = ROOT / "visualizer/prototype"
def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True, encoding="utf-8").strip()
def hashes():
    files = [p for p in PROTO.iterdir() if p.is_file() and p.suffix in {".js", ".mjs", ".html", ".css", ".json"}]
    files += [p for p in (ROOT / "visualizer/assets").rglob("*") if p.is_file()]
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}
parser = argparse.ArgumentParser()
parser.add_argument("--out", required=True)
args = parser.parse_args()
out = ROOT / args.out
if out.exists():
    raise SystemExit("Use a new output directory to preserve previous attempts")
out.mkdir(parents=True)
package = json.loads((PROTO / "package.json").read_text(encoding="utf-8-sig"))
command = package["scripts"]["test"].split()
if command[:2] != ["node", "--test"]:
    raise SystemExit("Review the test command before changing this runner")
command.insert(2, "--test-reporter=tap")
head = git("rev-parse", "HEAD")
before = hashes()
run = subprocess.run(command, cwd=PROTO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
(out / "unit.log").write_bytes(run.stdout)
after = hashes()
log = run.stdout.decode("utf-8", errors="replace")
counts = {key: int(match.group(1)) if (match := re.search(r"^# " + key + r" (\d+)\s*$", log, re.M)) else None
          for key in ["tests", "pass", "fail", "cancelled", "skipped", "todo"]}
record = {
    "recordedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "sourceCommit": head, "headAfter": git("rev-parse", "HEAD"),
    "command": command, "exitCode": run.returncode, **counts,
    "sourceUnchangedDuringChecks": before == after,
    "sourceHashes": before,
    "changedDuringChecks": [key for key in set(before) | set(after) if before.get(key) != after.get(key)]
}
(out / "runtime-manifest.json").write_bytes((json.dumps(record, indent=2) + "\n").encode())
print(json.dumps({key: value for key, value in record.items() if key != "sourceHashes"}, indent=2))
print("Pinned source/test/config/asset files:", len(before))
raise SystemExit(run.returncode or (0 if before == after and record["headAfter"] == head else 2))
