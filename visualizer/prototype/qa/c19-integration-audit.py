"""Source/evidence audit for the bounded C19 review, not the C20 matrix."""
import argparse, datetime, hashlib, json, pathlib, subprocess

ROOT = pathlib.Path(__file__).resolve().parents[3]
PROTO = ROOT / "visualizer/prototype"
BASE = "3109503b2f7d385e04c04e1cd95ecc6acc926701"
def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True, encoding="utf-8").strip()
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def audit():
    c18 = json.loads((PROTO / "evidence/c18-combined/runtime-manifest.json").read_text(encoding="utf-8-sig"))
    comparison = [{"path": name, "expected": expected, "actual": digest(ROOT / name)}
                  for name, expected in c18["sourceHashes"].items()]
    selected = sorted(p for p in PROTO.iterdir() if p.is_file() and p.suffix in
                      {".js", ".mjs", ".html", ".css", ".json"})
    selected += sorted(p for p in (ROOT / "visualizer/assets").rglob("*") if p.is_file())
    source_hashes = {p.relative_to(ROOT).as_posix(): digest(p) for p in selected}
    changed = git("diff", "--name-only", BASE).splitlines()
    historical = [p for p in changed if p.startswith("visualizer/prototype/evidence/")
                  and not p.startswith("visualizer/prototype/evidence/c19/")]
    original_art = [p for p in changed if p.startswith("visualizer/assets/")]
    return {
        "recordedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "head": git("rev-parse", "HEAD"), "baseline": BASE,
        "branch": git("branch", "--show-current"),
        "c18Runtime": c18["sourceCommit"],
        "c18ComparedHashes": len(comparison),
        "c18ChangedPaths": [row for row in comparison if row["expected"] != row["actual"]],
        "productionAndAssetHashes": source_hashes,
        "changedPaths": changed,
        "changedHistoricalEvidence": historical,
        "changedOriginalArtwork": original_art,
        "sourceSetup": json.loads((PROTO / "observation-source.json").read_text(encoding="utf-8-sig")),
        "workingTree": git("status", "--short")
    }
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = pathlib.Path(args.output)
    if not output.is_absolute():
        output = ROOT / output
    if output.exists():
        raise SystemExit("Refusing to overwrite preserved audit evidence")
    result = audit()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items()
                      if key not in {"productionAndAssetHashes", "workingTree", "changedPaths"}}, indent=2))
    print("Pinned production/asset files:", len(result["productionAndAssetHashes"]))
if __name__ == "__main__":
    main()
