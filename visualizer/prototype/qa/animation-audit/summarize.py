"""Summarize and pin an actual animation audit without converting execution into visual approval."""
import argparse, hashlib, json, subprocess
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("archive", type=Path)
p.add_argument("destination", type=Path)
p.add_argument("--runtime", required=True)
args = p.parse_args()
archive = args.archive.resolve()
destination = args.destination.resolve()
destination.mkdir(parents=True, exist_ok=True)
repo = Path(__file__).resolve().parents[4]
audit = json.loads((archive/"audit.json").read_text(encoding="utf-8"))
if not audit.get("completed") or audit.get("errors"):
    raise SystemExit("Audit is not complete; retain its failure evidence before qualification.")
verified = []
for name, expected in audit.get("sources", {}).items():
    data = subprocess.check_output(["git", "show", args.runtime+":"+name], cwd=repo)
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise SystemExit("Served source does not match selected Git object: "+name)
    verified.append({"path":name,"sha256":actual})
files = []
for file in sorted(archive.rglob("*")):
    if file.is_file() and file.name != "archive-manifest.json":
        files.append({"path":file.relative_to(archive).as_posix(),"bytes":file.stat().st_size,
                      "sha256":hashlib.sha256(file.read_bytes()).hexdigest()})
manifest = {"archive":str(archive),"runtime":args.runtime,"files":files}
raw = (json.dumps(manifest, indent=2)+"\n").encode("utf-8")
(archive/"archive-manifest.json").write_bytes(raw)
index_file = archive/"sheet-index.json"
sheet_index = json.loads(index_file.read_text(encoding="utf-8")) if index_file.exists() else []
summary = {
    "schema":"agent-visualizer.audit-archive.v1","runtime":args.runtime,
    "archive":str(archive),"manifest":"archive-manifest.json",
    "manifestSha256":hashlib.sha256(raw).hexdigest(),
    "files":len(files),"bytes":sum(x["bytes"] for x in files),
    "plannedCases":len(audit.get("selected",[])),
    "capturedCases":sum(bool(x.get("completed")) for x in audit["cases"]),
    "skippedCases":[x for x in audit["cases"] if x.get("skipped")],
    "originalStagePNGs":sum(x.get("frames",0) for x in audit["cases"]),
    "contactSheets":sum(x.get("sheetPairs",0)*2 for x in sheet_index),
    "nativeRecordings":len(audit.get("motion",[])),
    "companions":audit.get("companions",[]),"errors":audit["errors"],
    "elapsedMs":audit["elapsedMs"],"servedGitPayloads":verified,
    "reviewStatus":"Execution complete; consult separately attributed visual reviews.",
    "sourcesMeaning":"Every direct-audit served payload matched the exact selected Git blob. Companion receipts retain their own served hashes."
}
(destination/"archive-index.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
(destination/"audit.json").write_bytes((archive/"audit.json").read_bytes())
(destination/"sheet-index.json").write_text(json.dumps(sheet_index,indent=2)+"\n",encoding="utf-8")
print(json.dumps({k:summary[k] for k in ["runtime","files","bytes","plannedCases","capturedCases","originalStagePNGs","contactSheets","nativeRecordings","manifestSha256"]}))
