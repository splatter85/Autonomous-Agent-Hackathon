"""Build compact scene and close-up review sheets from visual-audit receipts."""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

p=argparse.ArgumentParser()
p.add_argument("root",type=Path)
args=p.parse_args()
root=args.root
font_path=next((p for p in [Path("C:/Windows/Fonts/arial.ttf"),Path("/System/Library/Fonts/Supplemental/Arial.ttf")] if p.exists()),None)
font=ImageFont.truetype(str(font_path),16) if font_path else ImageFont.load_default()
summary=[]
def detail_crop(image, action, frame, kind=None):
    width,height=image.size
    action=action.removesuffix("-v1")
    # H receipts retain actual projected grips, so detailed contact sheets use
    # the painted camera transform instead of assuming the default wide view.
    points=frame.get("facePoints",[]) if kind in {"face","wardrobe"} else []
    if points:
        sx=width/max(1,frame.get("width",width)); sy=height/max(1,frame.get("height",height))
        xs=[q["x"]*sx for q in points]; ys=[q["y"]*sy for q in points]
        return image.crop((round(max(0,min(xs)-160)),round(max(0,min(ys)-(120 if kind=="wardrobe" else 35))),round(min(width,max(xs)+160)),round(min(height,max(ys)+70))))
    if kind in {"effects","window","office","receiving","story"}:
        bounds={"effects":(.12,0,.98,.88),"window":(.24,0,.82,.60),"office":(.1,.32,.94,.83),"receiving":(0,.28,.43,.88),"story":(.25,.15,.91,.86)}[kind]
        return image.crop(tuple(round(n*(width if i%2==0 else height)) for i,n in enumerate(bounds)))
    grips=[g for g in (frame.get("grips",{}) or {}).values() if g]
    if grips and not action.startswith(("environment.","outdoors.","receiving.")):
        sx=width/max(1,frame.get("width",width)); sy=height/max(1,frame.get("height",height))
        xs=[g["x"]*sx for g in grips]; ys=[g["y"]*sy for g in grips]
        l=max(0,min(xs)-120); r=min(width,max(xs)+120)
        t=max(0,min(ys)-150); b=min(height,max(ys)+100)
        if r-l>10 and b-t>10:
            return image.crop((round(l),round(t),round(r),round(b)))
    activity=frame.get("decoration",{}) or {}
    position=activity.get("position")
    if position and action in {"decor-duck-squeak","decor-cart-double-take"}:
        x=position["x"]/1536
        y=position["y"]/865
        if action=="decor-duck-squeak":
            bounds=(x-.20,y-.28,x+.20,y+.13)
        else:
            bounds=(x-.15,y-.22,x+.21,y+.12)
    else:
        bounds=(.18,.25,.86,.86)
    left,top,right,bottom=(max(0,min(1,k)) for k in bounds)
    return image.crop((round(width*left),round(height*top),round(width*right),round(height*bottom)))

for receipt in sorted(root.glob("*/*/receipt.json")):
    data=json.loads(receipt.read_text(encoding="utf-8"))
    frames=data.get("frames",[])
    if not frames:
        continue
    sheets=receipt.parent/"sheets"
    sheets.mkdir(exist_ok=True)
    details=receipt.parent/"details"; details.mkdir(exist_ok=True)
    for frame in frames:
        native=Image.open(receipt.parent/frame["file"]).convert("RGB")
        detail_crop(native,data["action"],frame,data.get("closeup")).save(details/(Path(frame["file"]).stem+".png"))
    for start in range(0,len(frames),12):
        chunk=frames[start:start+12]
        width,height=420,236
        for close in (False,True):
            canvas=Image.new("RGB",(width*3,(height+46)*((len(chunk)+2)//3)), "#161b20")
            draw=ImageDraw.Draw(canvas)
            for i,frame in enumerate(chunk):
                image=Image.open(receipt.parent/frame["file"]).convert("RGB")
                if close:
                    # The originals and full-scene sheets preserve the fixed camera.
                    image=detail_crop(image,data["action"],frame,data.get("closeup"))
                image.thumbnail((width,height),Image.Resampling.LANCZOS)
                x=(i%3)*width;y=(i//3)*(height+46)
                label=f"{frame['file']}  {frame['phase'][:43]}"
                draw.text((x+4,y+3),label,font=font,fill="white")
                activity=frame.get("decoration",{}) or {}
                owners=[k+":"+v["side"] for k,v in frame.get("held",{}).items()]
                owners.extend(str(activity[k]) for k in ("owner","depth") if activity.get(k))
                if activity.get("payoff"):
                    owners.append("payoff")
                summary_label=" · ".join(owners)
                reason_label=" / ".join(frame["reasons"])
                draw.text((x+4,y+22),(" | ".join(s for s in (summary_label,reason_label) if s))[:51],font=font,fill="#b8c9d4")
                canvas.paste(image,(x+(width-image.width)//2,y+44))
            canvas.save(sheets/f"{'detail' if close else 'scene'}-{start//12+1:02}.jpg",quality=92)
    summary.append({"character":data["character"],"action":data["action"],"frames":len(frames),"location":str(receipt.parent.relative_to(root)),"sheetPairs":(len(frames)+11)//12})
(root/"sheet-index.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
print(f"{len(summary)} action cases, {sum(x['frames'] for x in summary)} original screenshots, {2*sum(x['sheetPairs'] for x in summary)} contact sheets")
