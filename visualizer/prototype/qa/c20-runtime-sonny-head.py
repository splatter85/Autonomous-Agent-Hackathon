"""Build a fixed-head crop from stamped native Sonny video and actual decoded frame times."""
import argparse
import io
import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw

def run(case,index,out):
    out.mkdir(parents=True,exist_ok=False)
    states=[json.loads(line) for line in (case/"states.ndjson").read_text(encoding="utf8").splitlines()]
    entries=json.loads(index.read_text(encoding="utf8"))
    if isinstance(entries,dict):entries=entries["frames"]
    hat=[(f,states[f["stateID"]]) for f in entries if f["act"]=="hat" and states[f["stateID"]]["hat"] in ("right","head")]
    start=min(r["ms"] for r in states if r["act"]=="hat")
    cuts=[.32,1.58,2.08,2.48,2.72,3.05,3.30,3.69,4.20,4.83,5.70,6.35]
    rows=[]
    board=Image.new("RGB",(990,960),"#172027")
    for i,offset in enumerate(cuts):
        f,r=min(hat,key=lambda pair:abs((pair[1]["ms"]-start)/1000-offset))
        x,y,w,h=r["stage"]
        assert [x,y,w,h]==[41,190,1129,636],r["stage"]
        pts=f["videoSeconds"]
        raw=subprocess.check_output(["ffmpeg","-loglevel","error","-threads","1","-ss",str(pts),
          "-i",str(case/"workshop.webm"),"-frames:v","1","-vf","crop=330:220:470:210","-f","image2pipe","-vcodec","png","pipe:1"])
        tile=Image.open(io.BytesIO(raw))
        left=i%3*330;top=i//3*240
        board.paste(tile,(left,top+20))
        ImageDraw.Draw(board).text((left+4,top+3),f"{pts:.2f}s  {r['hat']}  #{r['id']}",fill="white")
        rows.append(dict(videoSeconds=pts,stateID=r["id"],elapsedMs=round(r["ms"]-start,1),hatOwner=r["hat"],
                         sourceFrame=f["videoFrame"],rightGrip=r["right"],neck=r["neck"]))
    board.save(out/"fixed-head.jpg",quality=91)
    (out/"frames.json").write_text(json.dumps(dict(case=case.as_posix(),stage=[41,190,1129,636],
         crop=[470,210,330,220],frames=rows),indent=2)+"\n",encoding="utf8")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ["case","index","out"]:parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args()
    run(args.case,args.index,args.out)
