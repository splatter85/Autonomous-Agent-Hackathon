"""Source-pinned C20 inventory and package-suite evidence. No browser automation."""
import argparse,datetime,hashlib,json,pathlib,re,subprocess,sys,urllib.request
P=pathlib.Path(__file__).resolve().parents[1]
R=P.parents[1]
def git(*args):
    return subprocess.check_output(["git","-C",str(R),*args],text=True,encoding="utf-8").strip()
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def production(path):
    p=path.relative_to(R).as_posix()
    return p.startswith("visualizer/") and not any(x in p.split("/") for x in ("evidence","work-notes","qa","node_modules","__pycache__")) and path.is_file()
def inventory():
    files=git("ls-files","visualizer").splitlines()
    rows=[]
    for rel in files:
        path=R/rel
        if production(path): rows.append({"path":rel,"bytes":path.stat().st_size,"sha256":sha(path)})
    return rows
ap=argparse.ArgumentParser()
ap.add_argument("--tag",default="q1")
ap.add_argument("--unit",action="store_true")
args=ap.parse_args()
out=P/"evidence"/"c20"/"integration"/args.tag
out.mkdir(parents=True,exist_ok=True)
before=inventory()
manifest={"schema":"c20-source-manifest.v1","generated_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"candidate_commit":git("rev-parse","HEAD"),"branch":git("branch","--show-current"),"production_definition":"All tracked visualizer files recursively excluding qa, evidence, work-notes, node_modules and __pycache__; includes nested fixtures, assets, configs, tests and entry docs.","files":before,"runtime_comparison_base":"553296fb34b8d8a57b7b8bff8295b37a9b578755","changes_from_c19_tested":git("diff","--name-only","553296fb34b8d8a57b7b8bff8295b37a9b578755","HEAD","--","visualizer").splitlines(),"git_status":git("status","--porcelain"),"node":subprocess.check_output(["node","--version"],text=True).strip(),"python":sys.version,"historical_evidence_tree":git("rev-parse","bdc87a2440fb0f05f5d13a0d3911d62a938601dd:visualizer/prototype/evidence"),"maintained_source":json.loads((P/"observation-source.json").read_text(encoding="utf-8-sig")),"music_config":json.loads((P/"automatic-dj.config.json").read_text(encoding="utf-8-sig"))}
http=[]
for row in before:
    rel=row["path"]
    if not rel.startswith("visualizer/prototype/") or rel.endswith((".md",".test.mjs")): continue
    if "/fixtures/" in rel or pathlib.Path(rel).parent.as_posix()=="visualizer/prototype":
        try:
            data=urllib.request.urlopen("http://127.0.0.1:56020/"+rel[len("visualizer/"):],timeout=10).read()
            http.append({"path":rel,"sha256":hashlib.sha256(data).hexdigest(),"matches_disk":hashlib.sha256(data).hexdigest()==row["sha256"]})
        except Exception as e: http.append({"path":rel,"error":str(e)})
manifest["http_source_checks"]=http
manifest["http_all_match"]=all(r.get("matches_disk") for r in http)
if args.unit:
    package=json.loads((P/"package.json").read_text())
    cmd=package["scripts"]["test"].split()
    cmd.insert(2,"--test-reporter=tap")
    r=subprocess.run(cmd,cwd=P,capture_output=True,encoding="utf-8",errors="replace")
    (out/"unit.log").write_text(r.stdout+r.stderr,encoding="utf-8")
    manifest["unit"]={"command":cmd,"exit_code":r.returncode,"summary":[x for x in r.stdout.splitlines() if re.match(r"# (tests|suites|pass|fail|cancelled|skipped|todo|duration_ms)",x)]}
manifest["stable_during_check"]=inventory()==before
manifest["head_after"]=git("rev-parse","HEAD")
manifest["inventory_sha256"]=hashlib.sha256(json.dumps(before,sort_keys=True,separators=(",",":")).encode()).hexdigest()
(out/"source-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"output":str(out),"head":manifest["candidate_commit"],"files":len(before),"sha256":manifest["inventory_sha256"],"http_all_match":manifest["http_all_match"],"stable":manifest["stable_during_check"],"unit":manifest.get("unit")},indent=2))
if not manifest["stable_during_check"] or not manifest["http_all_match"] or (args.unit and manifest["unit"]["exit_code"]): sys.exit(1)
