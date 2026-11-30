"""Read-only Package I preservation checks. Writes a new I evidence receipt only."""
import argparse
from datetime import UTC, datetime
import hashlib
from http.client import HTTPConnection
import json
from pathlib import Path
import re
import runpy
import socket
import subprocess

RELEASE_ROOT = Path.home() / "agent-visualizer-releases"
EARLY_RELEASES = {
    "av20-a85f798/codex": ("a85f798ef000934022b64dcfaba782e4e99552e2", "db5599394352062ab07d655da50ea8441196189f1a50059a048c6a53b4e6957c"),
    "av20-a85f798/hermes": ("a85f798ef000934022b64dcfaba782e4e99552e2", "db5599394352062ab07d655da50ea8441196189f1a50059a048c6a53b4e6957c"),
    "package-f-ed7107d": ("ed7107de5d7f3f5db958f51934bb4f55f0b716b4", "ef83a920a80980f56bacad0c10bf066659be36af99c1936100656af9fb091ce7"),
    "package-f-f388f79": ("f388f7965dcf217788f050db7e75ed5bad653961", "a420cfdc12cebe52f5a05f104a642e75cefb5719a11c35550f387fcd626a809d"),
    "package-g-checkpoint-68e0aab": ("68e0aabf0a3d9e3c74cce26ccaa69d6778a697c2", "e5c9fc40b0256d9b5403779610722cbb4d7e126c942bfcbfd0000114dbb8e251"),
    "package-g-checkpoint-fba1743": ("fba1743572ec0474b24715e1e47d4daaf624acba", "a2f6b0039d6253d0bbac856d7deec3a77ad8b49ba1dde8dd0d61d7ac5dec8910"),
    "package-g-b12ea00": ("b12ea00f2a3fdb1818b907c01d720296ae5fb097", "34a64b200d87d9fc2e8c5011b6ba952ed4a136821990b96a768d00f6939947a3"),
    "package-h-c0a8b4c": ("c0a8b4c15de4ae045a6a22e9582397a16da33ec5", "082a14a571021531e9a4431372e01e65e5730ff60b78fc27d387bc783487aeae"),
    "package-h-1ab0b9c": ("1ab0b9ca95767dbed7aa8f52d3c8acdf6108b1c9", "bf504b04caab421879c314b14579e882991083e0157061292d24f08f99458fe9"),
}
STAGES = ["agent-visualizer-polish-i" + suffix for suffix in ("", "-i1", "-i2", "-i3", "-phase2")]
ADDED = ["prototype/worker-groove.mjs", "prototype/music-performance.mjs", "prototype/performance-beat-grid.mjs"]
RUNTIME_SCOPE = {
    "app.js", "automatic-dj-core.mjs", "automatic-dj.mjs", "automatic-dj.test.mjs",
    "background-colleagues.mjs", "background-colleagues.test.mjs", "c18-dj-library.mjs",
    "c18-dj-setup.mjs", "cast-rig.js", "music-performance.mjs", "music-performance.test.mjs",
    "music-setup.html", "music-tags.mjs", "package.json", "performance-beat-grid.mjs",
    "performance-beat-grid.test.mjs", "pixel-rig.js", "test-studio-catalog.mjs",
    "test-studio-inspector.mjs", "test-studio-inspector.test.mjs", "test-studio-runtime.mjs",
    "worker-groove.mjs", "worker-groove.test.mjs",
}
BOUNDARIES = ["visualizer/prototype/" + v for v in (
    "observations.js", "observation-feed.mjs", "observation-source.json", "sandbox-control.mjs",
    "receiving-arrivals.mjs", "receiving-couriers.mjs", "receiving-delivery.mjs", "receiving-equipment.mjs",
)] + ["tools/desk_view.py", "tools/make_viewer_bundle.py"]
ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "visualizer/prototype/evidence/polish-i/preservation"


def git(repo, *args, input=None):
    return subprocess.check_output(["git", "--no-optional-locks", "--no-replace-objects", "-C", str(repo), *args], input=input)


def git_blobs(repo, pin, names):
    queries = "".join(f"{pin}:{name}\n" for name in names).encode("utf-8")
    response = git(repo, "cat-file", "--batch", input=queries)
    blobs = {}
    position = 0
    for name in names:
        heading_end = response.index(b"\n", position)
        heading = response[position:heading_end].split()
        assert len(heading) == 3 and heading[1] == b"blob", (name, heading)
        start = heading_end + 1
        stop = start + int(heading[2])
        assert response[stop:stop + 1] == b"\n", name
        blobs[name] = response[start:stop]
        position = stop + 1
    assert position == len(response)
    return blobs


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("utf-8")


def block(text, label):
    value = re.search(r"```" + label + r"\s*\n(.*?)\n```", text, flags=re.S)
    if not value:
        raise ValueError("Missing native block " + label)
    return json.loads(value.group(1))


def checkout_text(data):
    return data.decode("utf-8-sig").replace("\r\n", "\n")


def verify_release(repo, release, pin, expected_hash):
    assert release.resolve().is_relative_to(RELEASE_ROOT.resolve()), release
    assert not any(p.is_symlink() or p.is_junction() for p in [release, *release.parents] if p.is_relative_to(RELEASE_ROOT)), release
    raw = (release / "viewer-release.json").read_bytes()
    manifest = json.loads(raw)
    assert sha(raw) == expected_hash and raw == canonical(manifest), release
    assert manifest["profile"] == "agent-visualizer.static-release.v1"
    assert manifest["sourceCommit"] == manifest["exporterSourceCommit"] == pin
    exporter = git(repo, "show", pin + ":visualizer/export_viewer.py")
    assert manifest["exporterSha256"] == sha(exporter) and manifest["exporterCheckoutForm"] == "git"
    assert git(repo, "rev-parse", pin + ":visualizer/export_viewer.py").decode().strip() == manifest["exporterGitBlob"]
    fields = {key: value for key, value in manifest.items() if key != "manifestFieldsSha256"}
    assert sha(canonical(fields)) == manifest["manifestFieldsSha256"]
    allowlist_bytes = git(repo, "show", pin + ":visualizer/release-files.txt")
    allowlist = set(allowlist_bytes.decode().splitlines())
    assert set(manifest["files"]) == allowlist and sha(allowlist_bytes) == manifest["releaseListSha256"]
    entries = list(release.rglob("*"))
    assert not any(item.is_symlink() or item.is_junction() for item in [release, *entries])
    found = {item.relative_to(release).as_posix() for item in entries if item.is_file()}
    assert found == allowlist | {"viewer-release.json"}
    directories = {parent.as_posix() for name in allowlist for parent in Path(name).parents if parent != Path(".")}
    assert {item.relative_to(release).as_posix() for item in entries if item.is_dir()} == directories
    inventory = {}
    names = sorted(allowlist)
    original = git_blobs(repo, pin, ["visualizer/" + name for name in names])
    for name in names:
        data = (release / name).read_bytes()
        meta = manifest["files"][name]
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\x00" + data).hexdigest()
        assert data == original["visualizer/" + name], (release, name)
        assert sha(data) == meta["sha256"] and len(data) == meta["bytes"] and blob == meta["gitBlob"], name
        inventory[name] = meta
    assert json.loads((release / manifest["entryOwnedConfig"]).read_bytes()) == {"enabled": False}
    return {"path": str(release), "pin": pin, "manifestSha256": sha(raw), "disabledSource": True,
            "payloads": len(inventory), "bytes": sum(item["bytes"] for item in inventory.values()),
            "payloadInventoryDigest": sha(canonical(inventory))}



def list_tree(repo, pin, *prefixes):
    raw = git(repo, "ls-tree", "-r", "-z", "--name-only", pin, "--", *prefixes)
    return [part.decode() for part in raw.split(b"\0") if part]


def checkout_matches(original, working, name):
    if original == working:
        return
    text_types = {".json", ".js", ".mjs", ".md", ".txt", ".py", ".html", ".css", ".svg"}
    assert Path(name).suffix.lower() in text_types and working.replace(b"\r\n", b"\n") == original.replace(b"\r\n", b"\n"), name


def protected_runtime(repo, h_runtime, candidate, directory):
    subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", h_runtime, candidate], check=True)
    scope = {"visualizer/prototype/" + name for name in RUNTIME_SCOPE} | {"visualizer/release-files.txt"}
    # Limit this allowlist to source and release layout. Qualification and native
    # filing may have separate commits and are verified against the H record pin.
    changed = git(repo, "diff", "--name-only", h_runtime, candidate, "--", "visualizer", "tools").decode().splitlines()
    checked = [p for p in changed if not p.startswith((
        "visualizer/prototype/evidence/", "visualizer/prototype/work-notes/", "visualizer/prototype/qa/"))]
    assert not (set(checked) - scope), sorted(set(checked) - scope)
    assert all("visualizer/" + p in checked for p in ADDED), checked
    prior = git(repo, "show", h_runtime + ":visualizer/release-files.txt").decode().splitlines()
    new = git(repo, "show", candidate + ":visualizer/release-files.txt").decode().splitlines()
    assert new == prior + ADDED, "Unexpected removed/reordered release paths or additions"
    art_roots = ["visualizer/assets", "visualizer/concepts", "visualizer/references"]
    art = list_tree(repo, h_runtime, *art_roots)
    assert art and art == list_tree(repo, candidate, *art_roots), "Original art inventory changed"
    names = art + BOUNDARIES
    original, frozen = [git_blobs(repo, commit, names) for commit in [h_runtime, candidate]]
    hashes = {}
    for name in names:
        assert frozen[name] == original[name], name
        data = (directory / name).read_bytes()
        checkout_matches(original[name], data, name)
        hashes[name] = {"gitSha256": sha(original[name]), "checkoutSha256": sha(data)}
    return {"artAndReferenceFiles": len(art), "artCounts":{root:sum(n.startswith(root+"/") for n in art) for root in art_roots},
            "protectedAdaptersAndSource": BOUNDARIES, "changedRuntimeFiles": checked,
            "priorReleaseFiles": len(prior), "appendedReleaseFiles": ADDED, "files": hashes}


def native_and_history(repo, h_records, directory):
    board_path = "docs/WORK_ITEMS.md"
    board = lambda data: block(checkout_text(data), "tokenslang-board")
    old = board(git(repo, "show", h_records + ":" + board_path))
    new = board((directory / board_path).read_bytes())
    old_records = old["items"]
    prior_ids = [row["id"] for row in old_records]
    h_ids={"agent-visualizer-polish-h"+suffix for suffix in ["", *["-h"+str(i) for i in range(1,7)]]}
    h_statuses={r["id"]:r["status"] for r in old_records if r["id"] in h_ids}
    assert set(h_statuses)==h_ids and all(v=="completed" for v in h_statuses.values()), "H native closure not complete"
    assert not set(prior_ids).intersection(STAGES), "H record checkpoint already includes I"
    new_ids = [row["id"] for row in new["items"]]
    assert len(set(new_ids)) == len(new_ids)
    assert [r for r in new["items"] if r["id"] not in STAGES] == old_records, "Earlier records or order changed"
    assert [key for key in new_ids if key in STAGES] == STAGES
    assert {k:v for k,v in old.items() if k != "items"} == {k:v for k,v in new.items() if k != "items"}
    phase2 = next(row for row in new["items"] if row["id"] == STAGES[-1])
    assert phase2["status"] == "planned", phase2["status"]
    selected = lambda data: block(checkout_text(data), "tokenslang-work")
    previous_task = selected(git(repo, "show", h_records + ":WORK.md"))
    current_task = selected((directory / "WORK.md").read_bytes())
    assert current_task == previous_task, "Selected contest Builder task changed"
    order = json.loads(git(repo, "show", h_records + ":eutonos.work.json"))
    current = json.loads((directory / "eutonos.work.json").read_bytes())
    filtered = dict(current)
    for lane in ("current", "next"):
        filtered[lane] = [key for key in current[lane] if key not in STAGES]
    assert filtered == order, "Prior order or native lane changed"
    records = list_tree(repo, h_records, "RAM")
    original = git_blobs(repo, h_records, records)
    for name in records:
        checkout_matches(original[name], (directory / name).read_bytes(), name)
    h_closeout="visualizer/prototype/evidence/polish-h/ram-final/closeout.json"
    h_ram=json.loads(git(repo,"show",h_records+":"+h_closeout))
    capture=h_ram["result"]["result"]["capture"]
    assert h_ram["exit"]==0 and h_ram["receipt"]["receipt_state"]=="landed"
    assert h_ram["result"]["result"]["current_verified"] is True and capture["revision"]>=1
    assert capture["path"] in records and sha(original[capture["path"]])==capture["sha256"]
    assert sha((directory/capture["path"]).read_bytes())==capture["sha256"], "Prior H RAM checkout changed"
    roots = ["visualizer/prototype/evidence", "visualizer/prototype/work-notes"]
    history = [p for p in list_tree(repo, h_records, *roots) if "/evidence/polish-" in p or Path(p).name.startswith("polish-")]
    history_set = set(history)
    changed = git(directory, "diff", "--name-only", h_records, "--", *roots).decode().splitlines()
    assert not history_set.intersection(changed), sorted(history_set.intersection(changed))
    # The canonical table records independent human and producer decisions outside I.
    doc = (directory / "docs/campaigns/AGENT-VISUALIZER/README.md").read_text(encoding="utf-8-sig")
    old_doc = checkout_text(git(repo, "show", h_records + ":docs/campaigns/AGENT-VISUALIZER/README.md"))
    gates = {}
    for stage, state in {"AV11":"listening open", "AV15":"listening open", "AV16":"blocked", "AV17":"owner acceptance open", "AV19":"listening open"}.items():
        match = lambda s: next(line for line in s.splitlines() if line.startswith("| " + stage + " |"))
        before=match(old_doc).split("|")[3].strip()
        actual=match(doc).split("|")[3].strip()
        prefix="blocked" if stage=="AV16" else "active"
        assert before.lower().split(";")[0].strip()==actual.lower().split(";")[0].strip()==prefix, (stage,actual)
        assert state in before.lower() and state in actual.lower(), (stage,actual)
        gates[stage]={"previous":before,"current":actual,"exactWording":before==actual}
    assert "listening/fatigue" in doc.lower() and "listening/fatigue" in old_doc.lower()
    return {"hRecordCommit": h_records, "earlierBoardRecordsUnchangedInOrder": len(old_records),
            "earlierBoardDigest": sha(canonical(old_records)), "hClosedStages": h_statuses,
            "iStatuses":{r["id"]:r["status"] for r in new["items"] if r["id"] in STAGES}, "phase2Status":phase2["status"],
            "selectedBuilderDigest": sha(canonical(current_task)), "priorOrder": order, "observedOrder": current,
            "priorHRamReceipt":capture, "priorRam":len(records), "priorRamDigest":sha(canonical({p:sha(b) for p,b in original.items()})),
            "preservedHistoricalEvidenceAndNotePaths":len(history), "earlierGates": gates}


def listener_roots(expected):
    stats = subprocess.check_output(["netstat","-ano","-p","tcp"], text=True)
    ports="|".join(str(p) for p in expected)
    rows = re.findall(r"TCP\s+(\S+):("+ports+r")\s+\S+\s+LISTENING\s+(\d+)", stats)
    assert len(rows) == len(expected) and {int(port) for _,port,_ in rows} == set(expected), rows
    result = []
    for address, port, pid in rows:
        port,pid=int(port),int(pid)
        assert address == "127.0.0.1", (address,port)
        ps = f'(Get-CimInstance Win32_Process -Filter "ProcessId={pid}").CommandLine'
        command = subprocess.check_output(["powershell.exe","-NoProfile","-Command",ps],text=True).strip()
        # Match the full exporter-owned directory at an argument boundary.
        directory = re.search(r'--directory\s+(?:"([^"]+)"|(\S+))',command)
        serving = next((p for p in directory.groups() if p), "") if directory else ""
        assert Path(serving).resolve() == expected[port].resolve(), (port,serving,expected[port])
        expected_manifest=(expected[port]/"viewer-release.json").read_bytes()
        connection=HTTPConnection(address,port,timeout=5)
        try:
            connection.request("GET","/viewer-release.json")
            response=connection.getresponse()
            assert response.status==200, (port,response.status)
            served=response.read(len(expected_manifest)+1)
            assert served==expected_manifest, (port,"Persistent preview served a different manifest")
        finally:
            connection.close()
        result.append({"port":port,"pid":pid,"address":address,"directory":str(expected[port]),
                       "httpStatus":200,"manifestSha256":sha(served),"sourceCommit":json.loads(served)["sourceCommit"]})
    return sorted(result,key=lambda v:v["port"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",required=True,choices=["prior-releases","export","integrated"])
    parser.add_argument("--release-root",type=Path,default=RELEASE_ROOT)
    parser.add_argument("--h-runtime")
    parser.add_argument("--h-manifest")
    parser.add_argument("--i-runtime")
    parser.add_argument("--i-manifest")
    parser.add_argument("--i-directory", help="Actual direct child of the isolated release root; default package-i-<pin>")
    parser.add_argument("--i-preview-port", type=int, default=58025)
    parser.add_argument("--earlier-export", nargs=3, action="append", default=[], metavar=("NAME","COMMIT","MANIFEST"),
                        help="Verify an additional preserved immutable H or I checkpoint")
    parser.add_argument("--h-records",help="Explicit closed H documentation/native commit")
    parser.add_argument("--integrated-worktree",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if not __debug__:
        raise RuntimeError("Checks require normal Python assertion mode")
    release_root = args.release_root.resolve()
    assert release_root == RELEASE_ROOT.resolve(), "Use the isolated delivery directory"
    assert args.out.resolve().is_relative_to(OUTPUT.resolve()) and not args.out.exists(), "Choose a new I preservation receipt"
    targets=dict(EARLY_RELEASES)
    final=args.mode=="integrated"
    for name,pin,digest in args.earlier_export:
        assert re.fullmatch(r"package-[hi]-[a-z0-9-]+",name) and name.endswith(pin[:7]) and name not in targets
        assert re.fullmatch(r"[0-9a-f]{40}",pin) and re.fullmatch(r"[0-9a-f]{64}",digest)
        targets[name]=(pin,digest)
    if args.mode!="prior-releases":
        for pin,digest in [(args.h_runtime,args.h_manifest),(args.i_runtime,args.i_manifest)]:
            assert pin and re.fullmatch("[0-9a-f]{40}",pin) and digest and re.fullmatch("[0-9a-f]{64}",digest)
            assert git(ROOT,"rev-parse",pin+"^{commit}").decode().strip()==pin
        targets["package-h-"+args.h_runtime[:7]]=(args.h_runtime,args.h_manifest)
        i_directory=args.i_directory or "package-i-"+args.i_runtime[:7]
        assert re.fullmatch(r"package-i-[a-z0-9-]+",i_directory) and i_directory.endswith(args.i_runtime[:7])
        targets[i_directory]=(args.i_runtime,args.i_manifest)
    report={"passed":True,"mode":args.mode,"host":socket.gethostname(),"observedUtc":datetime.now(UTC).isoformat(),
            "driverSha256":sha(Path(__file__).read_bytes()),"isolatedReleaseRoot":str(release_root),"standalones":[]}
    for name,(pin,digest) in targets.items():
        report["standalones"].append(verify_release(ROOT,release_root/name,pin,digest))
    if args.mode!="prior-releases":
        report["protected"]=protected_runtime(ROOT,args.h_runtime,args.i_runtime,args.integrated_worktree or ROOT)
        report["allReleaseCopiesDisabledByDefault"]=True
        # Reuse the independent static closure traversal that qualified G and H.
        closure_name = "visualizer/prototype/qa/polish-g-export-closure.py"
        closure_source = ROOT / closure_name
        raw_closure = git(ROOT, "show", args.h_runtime + ":" + closure_name)
        checkout_matches(raw_closure, closure_source.read_bytes(), closure_name)
        release = release_root / i_directory
        closure = runpy.run_path(str(closure_source))["verify"](ROOT, release, args.i_runtime)
        assert set(ADDED) <= set(closure["entryStaticClosure"]["prototype/index.html"])
        closure["driverGitSha256"] = sha(raw_closure)
        report["iStaticDependencyClosure"]=closure
    if final:
        assert args.h_records and args.integrated_worktree and re.fullmatch("[0-9a-f]{40}",args.h_records)
        target=args.integrated_worktree.resolve()
        head=git(target,"rev-parse","HEAD").decode().strip()
        report["targetHead"]=head
        report["targetWorktree"]=str(target)
        report["targetBranch"]=git(target,"branch","--show-current").decode().strip()
        report["ancestorOfTarget"]={pin:subprocess.run(["git","-C",str(target),"merge-base","--is-ancestor",pin,head]).returncode==0
                                    for pin in (args.h_records,args.h_runtime,args.i_runtime)}
        # Also compare source bytes directly. A legitimate cherry-pick can keep
        # all payloads and tests identical under a different commit identity.
        release_names = git(ROOT,"show",args.i_runtime+":visualizer/release-files.txt").decode().splitlines()
        target_names = sorted(set("visualizer/"+p for p in release_names) |
                              set("visualizer/prototype/"+p for p in RUNTIME_SCOPE) | {"visualizer/release-files.txt"})
        frozen=git_blobs(ROOT,args.i_runtime,target_names)
        published=git_blobs(target,head,target_names)
        for name,data in frozen.items():
            assert published[name]==data, ("Target Git runtime differs", name)
            checkout_matches(data,(target/name).read_bytes(),name)
        report["targetMatchingRuntimeAndTestPaths"]=len(frozen)
        report["native"]=native_and_history(ROOT,args.h_records,target)
        dirs={p.name for p in release_root.iterdir() if p.is_dir() and p.name.startswith("package-")}
        expected={n for n in targets if n.startswith("package-")}
        assert dirs==expected, ("Unverified or missing package release directory",sorted(dirs^expected))
        roots={58021:"package-f-ed7107d",58022:"package-f-f388f79",58023:"package-g-b12ea00",
               58024:"package-h-"+args.h_runtime[:7],args.i_preview_port:i_directory}
        assert len(roots)==5 and 1024<=args.i_preview_port<=65535
        report["isolatedNumericLoopbackListeners"]=listener_roots({p:release_root/n for p,n in roots.items()})
        report["contestDeskBoundary"]={"exportDestinations":"Isolated release directories only",
             "activeDeskRequestsMade":0,"externalChangesByOtherActors":"Outside this readback",
             "independentStagedCopies":["av20-a85f798/codex","av20-a85f798/hermes"]}
    assert not args.out.exists()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("xb") as stream:
        stream.write(canonical(report))
    print(json.dumps({"mode":args.mode,"standalones":len(targets),
          "payloads":sum(r["payloads"] for r in report["standalones"]),
          "bytes":sum(r["bytes"] for r in report["standalones"]),"passed":True}))


if __name__=="__main__":
    main()
