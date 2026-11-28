"""Audit C20 deliverable links, historical preservation and exact runtime bytes."""
import argparse,hashlib,json,pathlib,re,subprocess,datetime
P=pathlib.Path(__file__).resolve().parents[1]
R=P.parents[1]
E=P/"evidence"/"c20"
A=argparse.ArgumentParser()
A.add_argument("--runtime",required=True)
A.add_argument("--candidate-dir",default="candidate-3",help="source-audit directory for the delivered runtime")
A.add_argument("--published",action="store_true",help="check only artifacts present in the Git index")
A.add_argument("--output-dir",type=pathlib.Path,default=E/"integration")
args=A.parse_args()
def git(*values):return subprocess.check_output(["git",*values],cwd=R)
def sha(value):return hashlib.sha256(value).hexdigest()
def read(p):return json.loads(p.read_bytes())
def in_index(p):
    return p in published or p in published_dirs

published=set()
published_dirs=set()
if args.published:
    published={R / name.decode("utf-8") for name in git("ls-files","-z").split(b"\0") if name}
    published_dirs={parent for path in published for parent in path.parents}
runtime_paths=git("ls-tree","-r","--name-only",args.runtime,"--","visualizer").decode().splitlines()
runtime_paths=[p for p in runtime_paths if not any("/"+x+"/" in "/"+p for x in ["qa","evidence","work-notes","node_modules"]) and not p.endswith(".md")]
mismatches=[]
pins=[]
for name in runtime_paths:
    live=(R/name).read_bytes()
    expected=git("show",args.runtime+":"+name)
    if live!=expected:mismatches.append(name)
    pins.append({"path":name,"sha256":sha(live),"bytes":len(live)})
source_manifest=read(E/"integration"/args.candidate_dir/"source-manifest.json")
source_rows=source_manifest["files"]
source_inventory_digest=sha(json.dumps(source_rows,sort_keys=True,separators=(",",":")).encode())
manifest_errors=[]
documentation_deltas=[]
if source_inventory_digest!=source_manifest["inventory_sha256"] or source_manifest["candidate_commit"]!=args.runtime:
    manifest_errors.append("candidate manifest digest or source")
for row in source_rows:
    data=(R/row["path"]).read_bytes()
    if (len(data),sha(data))==(row["bytes"],row["sha256"]):
        continue
    if row["path"]=="visualizer/CHECKPOINTS.md":
        frozen=git("show",args.runtime+":"+row["path"])
        if (len(frozen),sha(frozen))==(row["bytes"],row["sha256"]):
            documentation_deltas.append({"path":row["path"],"frozen":row["sha256"],"delivered":sha(data)})
            continue
    manifest_errors.append(row["path"])
media=[]
media_errors=[]
targeted_media=[]
groups=[(E/"visual"/"extended-matrix",media)]
if args.candidate_dir!="candidate-3":
    groups.append((E/"visual"/"blower-native-49c-codex",targeted_media))
for folder,destination in ((case,records) for path,records in groups for case in sorted(path.glob("*"))):
    video=folder/"workshop.webm"
    if not video.is_file() or (args.published and not in_index(video)):continue
    rec=read(folder/"receipt.json")
    actual=sha(video.read_bytes())
    if actual!=rec.get("recordingSHA256"):
        media_errors.append(folder.name+" video SHA-256 mismatch")
    telemetry=folder/"states.ndjson"
    if not telemetry.is_file() or sha(telemetry.read_bytes())!=rec.get("telemetrySHA256"):
        media_errors.append(folder.name+" telemetry SHA-256 mismatch")
    ffprobe=subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=codec_name,width,height:format=duration","-of","json",str(video)],capture_output=True)
    if ffprobe.returncode:
        media_errors.append(folder.name+" could not be probed")
        continue
    probe=json.loads(ffprobe.stdout)
    try:
        stream=probe["streams"][0]
        duration=float(probe["format"]["duration"])
    except (KeyError,IndexError,ValueError):
        media_errors.append(folder.name+" has no valid video stream or duration")
        continue
    if min(stream["width"],stream["height"])<600 or duration<=0 or (destination is media and rec.get("hiddenSamples")!=0):
        media_errors.append(folder.name+" invalid video dimensions, duration or visibility")
    destination.append({"case":folder.name,"source":rec["source"],"sha256":actual,"seconds":duration,"stream":stream})
previous="34af3b3a7b8e615583bcd548f8a0f8774aa4a3cc"
candidate3="a61fc64e13aa12c3a1a85e660ff3d617aae1cc92"
if len(media)!=16 or sum(row["source"]==candidate3 for row in media)!=6 or sum(row["source"]==previous for row in media)!=10:
    media_errors.append("canonical recordings must retain ten previous and six current capture pins")
if args.candidate_dir!="candidate-3" and (len(targeted_media)!=4 or any(row["source"]!=args.runtime for row in targeted_media)):
    media_errors.append("all four targeted blower recordings must pin the delivered runtime")
historical_changes=git("diff","--name-only","bdc87a2440fb0f05f5d13a0d3911d62a938601dd","--","visualizer/prototype/evidence").decode().splitlines()
historical_changes=[p for p in historical_changes if not p.startswith("visualizer/prototype/evidence/c20/")]
baseline="bdc87a2440fb0f05f5d13a0d3911d62a938601dd"
art_paths=[p for p in git("ls-tree","-r","--name-only",baseline,"--","visualizer").decode().splitlines() if "/evidence/" not in p and pathlib.Path(p).suffix.lower() in {".png",".jpg",".jpeg",".webp",".gif",".svg",".woff",".woff2",".mp3",".ogg",".wav"}]
art_changes=[p for p in art_paths if not (R/p).is_file() or (R/p).read_bytes()!=git("show",baseline+":"+p)]
docs=list((P/"work-notes").glob("c20-*.md"))+list(E.rglob("*.md"))+list(E.rglob("*.html"))
if args.published:docs=[p for p in docs if in_index(p)]
broken=[];checked=0
for p in docs:
    raw=p.read_text(encoding="utf-8")
    links=re.findall(r'!?\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)',raw)
    links+=re.findall(r'(?:href|src)="([^"]+)"',raw)
    for link in links:
        if re.match(r"^[a-z]+:",link,re.I) or link.startswith("#"):continue
        target=link.split("#")[0].split("?")[0]
        if not target:continue
        checked+=1
        resolved=(p.parent/target).resolve()
        if not resolved.exists() or (args.published and not in_index(resolved)):
            broken.append({"document":str(p.relative_to(R)),"target":link})
out=args.output_dir
out.mkdir(parents=True,exist_ok=True)
excluded={out/"file-manifest.json",out/"final-file-audit.json"}
inventory=[]
for p in sorted(E.rglob("*")):
    if p.is_file() and p not in excluded and (not args.published or in_index(p)):
        data=p.read_bytes()
        inventory.append({"path":str(p.relative_to(E)).replace("\\","/"),"bytes":len(data),"sha256":sha(data)})
oversize=[x for x in inventory if x["bytes"]>95*1024*1024]
report={"schema":"c20-evidence-audit.v1","utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
"runtime":args.runtime,"head":git("rev-parse","HEAD").decode().strip(),
"runtime_files":len(pins),"runtime_mismatches":mismatches,"runtime_pins":pins,
"historical_evidence_changes":historical_changes,"original_art_files":len(art_paths),"original_art_changes":art_changes,
"documents_checked":len(docs),"local_links_checked":checked,"broken_links":broken,
"candidate_manifest_files":len(source_rows),"candidate_inventory_sha256":source_inventory_digest,"candidate_manifest_errors":manifest_errors,"delivery_documentation_deltas":documentation_deltas,
"canonical_recordings":media,"targeted_runtime_recordings":targeted_media,"canonical_recording_errors":media_errors,"published_scope":args.published,
"evidence_files":len(inventory),"evidence_bytes":sum(x["bytes"] for x in inventory),
"oversize_files":oversize,"largest_files":sorted(inventory,key=lambda x:x["bytes"],reverse=True)[:12],
"passed":not(mismatches or historical_changes or art_changes or broken or oversize or manifest_errors or media_errors)}
(out/"file-manifest.json").write_text(json.dumps({"files":inventory},indent=2)+"\n",encoding="utf-8")
(out/"final-file-audit.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
print(json.dumps({k:v for k,v in report.items() if k not in ["runtime_pins","largest_files","canonical_recordings","targeted_runtime_recordings"]},indent=2))
raise SystemExit(0 if report["passed"] else 1)
