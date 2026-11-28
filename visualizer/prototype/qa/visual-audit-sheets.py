"""Build compact scene and close-up review sheets from visual-audit receipts."""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

p=argparse.ArgumentParser()
p.add_argument("root",type=Path)
args=p.parse_args()
root=args.root
font=ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf",16) if Path("/System/Library/Fonts/Supplemental/Arial.ttf").exists() else ImageFont.load_default()
summary=[]
for receipt in sorted(root.glob("*/*/receipt.json")):
    data=json.loads(receipt.read_text())
    frames=data["frames"]
    sheets=receipt.parent/"sheets"
    sheets.mkdir(exist_ok=True)
    for start in range(0,len(frames),12):
        chunk=frames[start:start+12]
        width,height=420,236
        for close in (False,True):
            canvas=Image.new("RGB",(width*3,(height+46)*((len(chunk)+2)//3)), "#161b20")
            draw=ImageDraw.Draw(canvas)
            for i,frame in enumerate(chunk):
                image=Image.open(receipt.parent/frame["file"]).convert("RGB")
                if close:
                    # Fixed central crop for hand/body work; preserve full scene separately.
                    w,h=image.size
                    image=image.crop((int(w*.18),int(h*.25),int(w*.86),int(h*.86)))
                image.thumbnail((width,height),Image.Resampling.LANCZOS)
                x=(i%3)*width;y=(i//3)*(height+46)
                label=f"{frame['file']}  {frame['phase'][:43]}"
                draw.text((x+4,y+3),label,font=font,fill="white")
                owners=" ".join(k+":"+v["side"] for k,v in frame.get("held",{}).items())
                draw.text((x+4,y+22),(" / ".join(frame["reasons"])+" "+owners)[:52],font=font,fill="#b8c9d4")
                canvas.paste(image,(x+(width-image.width)//2,y+44))
            canvas.save(sheets/f"{'detail' if close else 'scene'}-{start//12+1:02}.jpg",quality=92)
    summary.append({"character":data["character"],"action":data["action"],"frames":len(frames),"location":str(receipt.parent.relative_to(root)),"sheetPairs":(len(frames)+11)//12})
(root/"sheet-index.json").write_text(json.dumps(summary,indent=2)+"\n")
print(f"{len(summary)} action cases, {sum(x['frames'] for x in summary)} original screenshots, {2*sum(x['sheetPairs'] for x in summary)} contact sheets")
