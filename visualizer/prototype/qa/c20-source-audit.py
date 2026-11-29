"""Verify a frozen C20 tree, every served production input and the package suite."""
import argparse,datetime,hashlib,json,pathlib,re,subprocess,sys,urllib.request,urllib.parse
P=pathlib.Path(__file__).resolve().parents[1]
R=P.parents[1]
def git(*args):
    return subprocess.check_output(["git","-C",str(R),*args],text=True,encoding="utf-8").strip()
def sha(data):return hashlib.sha256(data).hexdigest()
def inventory():
    rows=[]
    for rel in git("ls-files","visualizer").splitlines():
        path=R/rel
        if not any(x in rel.split("/") for x in ("evidence","work-notes","qa","node_modules","__pycache__")) and path.is_file():
            rows.append({"path":rel,"bytes":path.stat().st_size,"sha256":sha(path.read_bytes())})
    return rows
ap=argparse.ArgumentParser()
ap.add_argument("--tag",default="candidate-4-qualified")
ap.add_argument("--unit",action="store_true")
ap.add_argument("--base-url",default="http://127.0.0.1:56024/")
args=ap.parse_args()
out=P/"evidence"/"c20"/"integration"/args.tag
out.mkdir(parents=True,exist_ok=True)
before=inventory()
manifest={
 "schema":"c20-source-manifest.v2",
 "generated_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "candidate_commit":git("rev-parse","HEAD"),
 "branch":git("branch","--show-current"),
 "harness_sha256":sha(pathlib.Path(__file__).read_bytes()),
 "server_base":args.base_url,
 "production_definition":"All tracked visualizer inputs recursively, excluding qa/evidence/work-notes/node_modules/__pycache__. Disk inventory includes tests and entry docs; HTTP checks cover all other inventoried inputs, including every asset and nested fixture.",
 "files":before,
 "runtime_comparison_base":"553296fb34b8d8a57b7b8bff8295b37a9b578755",
 "changes_from_c19_tested":git("diff","--name-only","553296fb34b8d8a57b7b8bff8295b37a9b578755","HEAD","--","visualizer").splitlines(),
 "node":subprocess.check_output(["node","--version"],text=True).strip(),
 "python":sys.version,
 "historical_evidence_tree":git("rev-parse","bdc87a2440fb0f05f5d13a0d3911d62a938601dd:visualizer/prototype/evidence"),
 "maintained_source":json.loads((P/"observation-source.json").read_text(encoding="utf-8-sig")),
 "music_config":json.loads((P/"automatic-dj.config.json").read_text(encoding="utf-8-sig"))
}
http=[]
for row in before:
    rel=row["path"]
    if rel.endswith(".md") or ".test." in pathlib.Path(rel).name:continue
    url=args.base_url.rstrip("/")+"/"+urllib.parse.quote(rel[len("visualizer/"):],safe="/")
    try:
        with urllib.request.urlopen(url,timeout=10) as response:data=response.read()
        http.append({"path":rel,"url":url,"sha256":sha(data),"matches_disk":sha(data)==row["sha256"]})
    except Exception as e:http.append({"path":rel,"url":url,"error":str(e)})
manifest["http_source_checks"]=http
manifest["http_all_match"]=bool(http) and all(r.get("matches_disk") for r in http)
if args.unit:
    cmd=json.loads((P/"package.json").read_text())["scripts"]["test"].split()
    cmd.insert(2,"--test-reporter=tap")
    result=subprocess.run(cmd,cwd=P,capture_output=True,encoding="utf-8",errors="replace")
    (out/"unit.log").write_text(result.stdout+result.stderr,encoding="utf-8")
    manifest["unit"]={"command":cmd,"exit_code":result.returncode,"summary":[s for s in result.stdout.splitlines() if re.match(r"# (tests|suites|pass|fail|cancelled|skipped|todo|duration_ms)",s)]}
manifest["stable_during_check"]=inventory()==before
manifest["head_after"]=git("rev-parse","HEAD")
manifest["inventory_sha256"]=sha(json.dumps(before,sort_keys=True,separators=(",",":")).encode())
(out/"source-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"output":str(out),"head":manifest["candidate_commit"],"files":len(before),"http_files":len(http),"sha256":manifest["inventory_sha256"],"http_all_match":manifest["http_all_match"],"stable":manifest["stable_during_check"],"unit":manifest.get("unit")},indent=2))
if not manifest["stable_during_check"] or not manifest["http_all_match"] or manifest["head_after"]!=manifest["candidate_commit"] or (args.unit and manifest["unit"]["exit_code"]):sys.exit(1)
