"""Inspect exact native 25 fps images bracketing C20's three coarse Pixel printer samples."""
import argparse
import json
from pathlib import Path
import subprocess
from PIL import Image,ImageDraw,ImageFont

def inspect(case,event,out):
    import io
    r=json.loads((case/"receipt.json").read_bytes())
    rows={s["id"]:s for s in (json.loads(line) for line in (case/"states.ndjson").read_bytes().splitlines())}
    full_map=json.loads((case/"video-frame-map.json").read_bytes())
    states={index:(pts,s) for index,pts,s in full_map["frames"]}
    start=event["previous"]["frame"]-2
    end=event["following"]["frame"]+5
    x,y,w,h=r["stageAtWork"]
    cx=round(x+364*w/1536)
    cy=round(y+577*h/865)
    cw,ch=212,124
    vf=f"select=between(n\\,{start}\\,{end}),crop={cw}:{ch}:{cx-cw//2}:{cy-ch//2}"
    raw=subprocess.check_output(["ffmpeg","-v","error","-threads","1","-i",str(case/"workshop.webm"),"-vf",vf,
        "-frames:v",str(end-start+1),"-fps_mode","passthrough","-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
    assert len(raw)==(end-start+1)*cw*ch*3
    width=cw*4
    height=((end-start+4)//4)*(ch+36)
    sheet=Image.new("RGB",(width,height),"#10202a")
    d=ImageDraw.Draw(sheet)
    font=ImageFont.truetype("consola.ttf",11)
    for index in range(start,end+1):
        j=index-start
        pts,z=states[index]
        state=rows[z]
        x=j%4*cw
        y=j//4*(ch+36)
        d.text((x+2,y),f"{pts/1000:.3f}s  video {index}  state {z}",font=font,fill="white")
        d.text((x+2,y+14),f"state - printer claim = {state['ms']-event['visualMs']:+.1f}ms",font=font,fill="#bed4e5")
        im=Image.frombytes("RGB",(cw,ch),raw[j*cw*ch*3:(j+1)*cw*ch*3])
        sheet.paste(im,(x,y+32))
    sheet.save(out/(case.name+".jpg"),quality=92)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("visual",type=Path);p.add_argument("alignment",type=Path);p.add_argument("out",type=Path)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    summary=json.loads(args.alignment.read_bytes())
    for event in summary["uncertainOrOutside"]:
        if event["name"]!="printer" or event["nearestDecodedErrorMs"]<=80:continue
        case=args.visual/"extended-matrix"/event["case"]
        if not case.exists():case=args.visual/"pre-note-hat-34af3b3"/"extended-matrix"/event["case"]
        inspect(case,event,args.out)
