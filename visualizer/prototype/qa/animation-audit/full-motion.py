"""Decode every frame of a native Studio recording, preserving frame order and time."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("motion", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--viewing-copy", type=Path)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
if any(args.output.iterdir()):
    raise SystemExit("Choose an empty review directory.")
meta = json.loads(args.motion.read_text(encoding="utf-8"))
raw = args.motion.parent / meta["video"]
ffmpeg = os.environ.get("FFMPEG_PATH", "ffmpeg")
ffprobe = os.environ.get("FFPROBE_PATH", "ffprobe")


def probe(file):
    content = subprocess.check_output([ffprobe, "-v","error","-select_streams","v:0","-show_frames",
        "-show_entries","frame=best_effort_timestamp_time:stream=width,height,avg_frame_rate:format=duration",
        "-of","json",str(file)])
    info = json.loads(content)
    pts = [float(f["best_effort_timestamp_time"]) for f in info["frames"]]
    assert pts and all(b > a for a,b in zip(pts, pts[1:])), "Recording presentation order"
    return info["streams"][0], pts


def digest(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def crop(l,t,r,b):
    l=max(0,math.floor(l/2)*2); t=max(0,math.floor(t/2)*2)
    r=min(width,math.ceil(r/2)*2); b=min(height,math.ceil(b/2)*2)
    assert r>l and b>t
    return [r-l,b-t,l,t]


def contact_region(boxes,margin=25):
    return crop(min(b[0] for b in boxes)-margin,min(b[1] for b in boxes)-margin,
                max(b[2] for b in boxes)+margin,max(b[3] for b in boxes)+margin)


stream, pts = probe(raw)
width,height = stream["width"],stream["height"]
regions={"scene":[width,height,0,0]}
samples=meta["samples"]
focus=[s for s in samples if s.get("theater") and 9 <= (s["dance"].get("scoreBeat") or 0) <= 15]
if focus:
    middle=focus[len(focus)//2]
    event=middle["theater"].get("event") or {}
    if str(event.get("id","")).startswith("bell-"):
        bell=[]
        for s in focus:
            b=s["theater"].get("bellBox")
            if b and b["width"]>0: bell.append([b["x"],b["y"],b["right"],b["bottom"]])
        if bell:
            r=contact_region(bell)
            regions["bell-and-partner"]=crop(r[2]-180,r[3]-14,r[2]+r[0]+12,r[3]+r[1]+30)
    for role in ("leadSlot","partnerSlot"):
        slot=event.get(role)
        boxes=[]
        if slot is None: continue
        for s in focus:
            scene=s["dance"]["bounds"]
            for actor in s["dance"]["actors"]:
                if actor["slot"]!=slot: continue
                b=actor["bounds"]; left=b["x"]+scene["left"]; top=b["y"]+scene["top"]
                boxes.append([left,top,left+b["width"],top+b["height"]])
        if boxes: regions[role]=contact_region(boxes,20)
    if meta["id"]=="dance.story-worker-answer":
        pts_worker=[(p["x"]+s["dance"]["bounds"]["left"],p["y"]+s["dance"]["bounds"]["top"])
            for s in focus for p in s["dance"]["worker"].values()]
        if pts_worker:
            regions["worker"]=contact_region([[x,y,x,y] for x,y in pts_worker],35)
# Every sheet uses source presentation order. There is no fps filter or seeking.
sheets={}
for name,area in regions.items():
    tile_width,cols,rows=(178,9,8) if name=="scene" else (210,7,8)
    part=args.output/name
    part.mkdir()
    draw="drawtext=fontfile='C\\:/Windows/Fonts/arial.ttf':text='%{n}  %{pts\\:hms}':fontsize=10:fontcolor=white:box=1:boxcolor=black@0.8:x=1:y=1"
    vf="crop="+":".join(map(str,area))+f",scale={tile_width}:-2,"+draw+f",tile={cols}x{rows}:padding=1:color=black"
    subprocess.run([ffmpeg,"-v","error","-i",str(raw),"-vf",vf,"-fps_mode","passthrough","-q:v","3",str(part/"%03d.jpg")],check=True)
    files=sorted(part.glob("*.jpg"))
    assert len(files)==math.ceil(len(pts)/(cols*rows))
    sheets[name]={"crop":area,"columns":cols,"rows":rows,"files":[f.name for f in files]}
# Independent contact traces are calculated from painted SVG registration,
# beside the complete film so numerical alignment never substitutes for sightlines.
painted=json.loads((args.motion.parent/meta["paintedFrames"]["file"]).read_text(encoding="utf-8"))["frames"]
previous={}
motion_stats={}
depth_violations=0
for f in painted:
    actors=f.get("actors",[])
    if any(b["floor"]["y"]+.15<a["floor"]["y"] for a,b in zip(actors,actors[1:])): depth_violations+=1
    for a in actors:
        actor=a["instance"]
        stat=motion_stats.setdefault(actor,{"kind":a["kind"],"design":a["design"],"moving":0,"unchangedHubs":0,"supportTravel":[],"maxTireFloorPx":0})
        old=previous.get(actor)
        previous[actor]=a
        if not old or a["opacity"]<.8 or not 0<=a["floor"]["x"]<=f["bounds"]["width"]: continue
        dist=lambda p,q: math.hypot(p["x"]-q["x"],p["y"]-q["y"])
        if a["kind"]=="rolling":
            for foot in a["feet"]:
                if foot["contact"]: stat["maxTireFloorPx"]=max(stat["maxTireFloorPx"],abs(foot["contact"]["y"]-a["floor"]["y"]))
        if dist(a["floor"],old["floor"])<=.7: continue
        stat["moving"]+=1
        if a["kind"]=="walking":
            d=[dist(x["contact"],y["contact"]) for x,y in zip(a["feet"],old["feet"]) if x["contact"] and y["contact"]]
            if d: stat["supportTravel"].append(min(d))
        elif all(x["hub"]==y["hub"] for x,y in zip(a["feet"],old["feet"])): stat["unchangedHubs"]+=1
for stat in motion_stats.values():
    values=sorted(stat.pop("supportTravel"))
    stat.update(measuredSupportFrames=len(values),supportMedianPx=values[len(values)//2] if values else None,
                supportMaxPx=values[-1] if values else None)
contact={"nativeSamples":len(painted),"depthViolations":depth_violations,"actors":list(motion_stats.values())}
view=None
if args.viewing_copy:
    dest=args.viewing_copy
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists(): raise SystemExit("A viewing copy already exists.")
    subprocess.run([ffmpeg,"-v","error","-i",str(raw),"-map","0:v:0","-c:v","libx264","-preset","fast","-crf","27",
        "-pix_fmt","yuv420p","-fps_mode","passthrough","-an","-movflags","+faststart",str(dest)],check=True)
    _,copy_pts=probe(dest)
    assert len(pts)==len(copy_pts)
    assert max(abs((a-pts[0])-(b-copy_pts[0])) for a,b in zip(pts,copy_pts)) < .001
    view={"path":str(dest),"sha256":digest(dest),"frames":len(copy_pts),"matchedPresentationTimes":True}
report={"raw":str(raw),"sha256":digest(raw),"event":meta["id"],"cast":meta["character"],"room":meta["room"],
        "headed":meta.get("headed"),"settled":meta["settled"],"size":[width,height],"frames":len(pts),
        "firstPTS":pts[0],"lastPTS":pts[-1],"ptsSeconds":pts,"contact":contact,"sheets":sheets,"viewingCopy":view,
        "method":"All source frames, left to right and top to bottom, with zero-based frame number and source presentation time. Empty positions at the end of a final sheet are padding. Capturing/decoding is separate from a reviewer decision."}
(args.output/"decoded.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
print(json.dumps({k:report[k] for k in ["event","frames","firstPTS","lastPTS","sha256"]}))
