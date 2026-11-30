"""Package I Phase 2 preservation, native readback and immutable export checks.
Reuse the qualified Phase 1 manifest verifier and static closure traversal.
This driver never updates a prior release or touches a contest desk.
"""
import argparse
from datetime import datetime, UTC
from http.client import HTTPConnection
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import re
import psutil

ROOT = Path(__file__).resolve().parents[3]
BASELINE = "7d5aaab12370c33d924ea540d64629e29dbf3e74"
def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", "--no-replace-objects", "-C", str(ROOT), *args])
def sha(data):
    return hashlib.sha256(data).hexdigest()
def text(data):
    return data.decode("utf-8-sig").replace("\r\n", "\n")
def listener_roots(expected, *, allow_duplicate_roots=False):
    """Verify every native listener identity, including same-root Windows binds."""
    stats=subprocess.check_output(["netstat","-ano","-p","tcp"],text=True)
    ports="|".join(str(p) for p in expected)
    rows=re.findall(r"TCP\s+(\S+):("+ports+r")\s+\S+\s+LISTENING\s+(\d+)",stats)
    assert {int(port) for _,port,_ in rows}==set(expected),rows
    if not allow_duplicate_roots: assert len(rows)==len(expected),rows
    result=[]
    for address,port,pid in rows:
        port,pid=int(port),int(pid)
        assert address=="127.0.0.1",(address,port,pid)
        process=psutil.Process(pid)
        argv=process.cmdline()
        assert Path(argv[0]).name.lower() in {"python.exe","pythonw.exe"},argv
        module=argv.index("-m")
        assert argv[module+1]=="http.server",argv
        assert str(port) in argv[module+2:],argv
        bind=argv.index("--bind")
        assert argv[bind+1]=="127.0.0.1",argv
        cwd=process.cwd()
        explicit="--directory" in argv
        serving=argv[argv.index("--directory")+1] if explicit else cwd
        assert Path(serving).resolve()==expected[port].resolve(),(pid,serving,expected[port])
        manifest=(expected[port]/"viewer-release.json").read_bytes()
        http=HTTPConnection(address,port,timeout=5)
        try:
            http.request("GET","/viewer-release.json")
            response=http.getresponse()
            served=response.read(len(manifest)+1)
            assert response.status==200 and served==manifest,(port,pid,response.status)
        finally: http.close()
        result.append({"port":port,"pid":pid,"parentPid":process.ppid(),"address":address,
            "createdUtc":datetime.fromtimestamp(process.create_time(),UTC).isoformat(),
            "arguments":argv,"cwd":cwd,"directory":str(expected[port]),
            "directoryMode":"explicit" if explicit else "process-cwd",
            "httpStatus":200,"manifestSha256":sha(served),
            "sourceCommit":json.loads(served)["sourceCommit"]})
    return sorted(result,key=lambda row:(row["port"],row["pid"]))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--runtime",required=True)
    parser.add_argument("--release",type=Path,required=True)
    parser.add_argument("--port",type=int,required=True)
    parser.add_argument("--expect-phase2",choices=["active","completed"],default="active")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    assert __debug__ and not args.out.exists()
    assert git("rev-parse",args.runtime+"^{commit}").decode().strip()==args.runtime
    old=runpy.run_path(str(ROOT/"visualizer/prototype/qa/polish-i-preservation.py"))
    closure=runpy.run_path(str(ROOT/"visualizer/prototype/qa/polish-g-export-closure.py"))
    report={"profile":"agent-visualizer.package-i2-preservation.v1","observedUtc":datetime.now(UTC).isoformat(),
            "baseline":BASELINE,"target":git("rev-parse","HEAD").decode().strip(),"runtime":args.runtime,
            "driverSha256":sha(Path(__file__).read_bytes()),"priorReleases":[],"passed":False}
    prior=json.loads(git("show",BASELINE+":visualizer/prototype/evidence/polish-i/preservation/integrated-readback.json"))
    for row in prior["standalones"]:
        report["priorReleases"].append(old["verify_release"](ROOT,Path(row["path"]),row["pin"],row["manifestSha256"]))
    report["priorPayloads"]=sum(row["payloads"] for row in report["priorReleases"])
    roots={row["port"]:Path(row["directory"]) for row in prior["isolatedNumericLoopbackListeners"]}
    report["priorListeners"]=listener_roots(roots,allow_duplicate_roots=True)
    report["priorListenerPolicy"]="Every observed PID checked; same-root duplicate binds allowed, no listener mutated"
    baseline_rows=old["block"](text(git("show",BASELINE+":docs/WORK_ITEMS.md")),"tokenslang-board")["items"]
    current_rows=old["block"]((ROOT/"docs/WORK_ITEMS.md").read_text(encoding="utf-8-sig"),"tokenslang-board")["items"]
    assert [row["id"] for row in current_rows]==[row["id"] for row in baseline_rows], "Existing native record order changed"
    mutable={"agent-visualizer-polish-i","agent-visualizer-polish-i-phase2"}
    for before,after in zip(baseline_rows,current_rows):
        if before["id"] not in mutable:
            assert before==after,("Prior native record changed",before["id"])
    states={row["id"]:row["status"] for row in current_rows if row["id"] in mutable}
    assert states["agent-visualizer-polish-i-phase2"]==args.expect_phase2,states
    if args.expect_phase2=="completed": assert states["agent-visualizer-polish-i"]=="completed",states
    report["native"]={"priorRecordsPreserved":len(baseline_rows)-len(mutable),"statuses":states,"allOrderPreserved":True}
    protected=old["BOUNDARIES"]+["WORK.md"]
    for name in protected:
        before=git("show",BASELINE+":"+name)
        assert git("show",args.runtime+":"+name)==before,("Protected Git source changed",name)
        assert text((ROOT/name).read_bytes())==text(before),("Protected checkout source changed",name)
    report["protectedPaths"]=protected
    for prefix in ["RAM","visualizer/assets","visualizer/prototype/evidence/polish-i","visualizer/prototype/evidence/polish-h",
                   "visualizer/prototype/evidence/polish-g","visualizer/prototype/evidence/polish-f","visualizer/prototype/evidence/polish-e"]:
        changes=git("diff","--name-status",BASELINE,"HEAD","--",prefix).decode().splitlines()
        assert all(line.startswith("A\t") for line in changes),("Prior immutable evidence or assets altered",prefix,changes)
    report["priorEvidenceAndRAM"]="No prior files deleted or modified in protected scopes"
    phase1=Path(r"C:\Users\splat\source\repos\autonomous-agent-hackathon-visualizer-i-phase1-20261129")
    recovered=phase1/"visualizer/prototype/evidence/polish-i/native/nav-maintenance-final.json"
    assert sha(recovered.read_bytes())=="4ba87118395cd00fed6d34328c2e178e1a4d999e25d4aa2ec910bd6f1e76cfda", "Original uncommitted Phase 1 evidence changed"
    report["phase1Development"]={"path":str(phase1),"originalUncommittedEvidenceSha256":sha(recovered.read_bytes()),
        "observedHead":subprocess.check_output(["git","--no-optional-locks","-C",str(phase1),"rev-parse","HEAD"]).decode().strip(),
        "observedStatus":subprocess.check_output(["git","--no-optional-locks","-C",str(phase1),"status","--porcelain"]).decode().splitlines()}
    manifest=(args.release/"viewer-release.json").read_bytes()
    report["newRelease"]=old["verify_release"](ROOT,args.release,args.runtime,sha(manifest))
    report["staticClosure"]=closure["verify"](ROOT,args.release,args.runtime)
    manifest_data=json.loads(manifest)
    http=HTTPConnection("127.0.0.1",args.port,timeout=20)
    http.request("GET","/viewer-release.json")
    response=http.getresponse()
    assert response.status==200 and response.read()==manifest
    for name,item in manifest_data["files"].items():
        http.request("GET","/"+name)
        response=http.getresponse()
        payload=response.read()
        assert response.status==200 and sha(payload)==item["sha256"] and len(payload)==item["bytes"],name
    http.close()
    report["newListener"]=listener_roots({args.port:args.release})
    report["httpPayloadsVerified"]=len(manifest_data["files"])
    report["sourceDisabledByDefault"]=json.loads((args.release/"prototype/observation-source.json").read_text())["enabled"] is False
    assert report["sourceDisabledByDefault"]
    report["contestDeskRequestsMade"]=0
    report["targetBranch"]=git("branch","--show-current").decode().strip()
    assert report["targetBranch"]=="work/agent-visualizer-polish-f-20261129"
    report["mainRefObservedOnly"]=git("rev-parse","refs/heads/main").decode().strip()
    report["passed"]=True
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_bytes((json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
    print(json.dumps({"passed":True,"priorReleases":len(report["priorReleases"]),"priorPayloads":report["priorPayloads"],
                      "newPayloads":report["httpPayloadsVerified"],"native":report["native"],"out":str(args.out)}))
if __name__=="__main__": main()
