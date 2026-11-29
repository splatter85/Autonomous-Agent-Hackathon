"""Index actual screenshots, compare casts by action, and prepare reviewer packets.
No visual quality score is assigned by this program; metadata flags are triage only.
"""
import argparse
import html
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

p=argparse.ArgumentParser()
p.add_argument("root",type=Path)
args=p.parse_args()
root=args.root
cast=["pixel","nexus","atlas","aureus"]
font_path=Path("/System/Library/Fonts/Supplemental/Arial.ttf")
font=ImageFont.truetype(str(font_path),18) if font_path.exists() else ImageFont.load_default()
cases={}
for r in sorted(root.glob("*/*/receipt.json")):
    d=json.loads(r.read_text())
    cases[(d["character"],d["action"])]=(r.parent,d)
compare=root/"compare"
compare.mkdir(exist_ok=True)
# Group casts by the actual phase recorded from the display.
comparisons={}
for action in dict.fromkeys(action for _,action in cases):
    folder=compare/action
    folder.mkdir(exist_ok=True)
    phases=list(dict.fromkeys(v["phase"] for (_,name),(_,d) in cases.items() if name==action for v in d["frames"]))
    comparisons[action]=[]
    for ordinal,phase in enumerate(phases):
        width,height=470,265
        sheet=Image.new("RGB",(width*3,(height+48)*len(cast)),"#171c21")
        draw=ImageDraw.Draw(sheet)
        for row,robot in enumerate(cast):
            entry=cases.get((robot,action))
            if not entry:continue
            originals,data=entry
            frames=[f for f in data["frames"] if f["phase"]==phase]
            if not frames:continue
            for col,(i,label) in enumerate([(0,"first"),(len(frames)//2,"middle"),(len(frames)-1,"last")]):
                frame=frames[i]
                im=Image.open(originals/frame["file"]).convert("RGB")
                im.thumbnail((width,height),Image.Resampling.LANCZOS)
                x=col*width;y=row*(height+48)
                draw.text((x+4,y+4),f"{robot}  {label}  {frame['file']}",font=font,fill="white")
                draw.text((x+4,y+26),phase[:49],font=font,fill="#b8c9d4")
                sheet.paste(im,(x+(width-im.width)//2,y+46))
        output=folder/f"{ordinal:02}-{''.join(c if c.isalnum() else '-' for c in phase.lower())[:70]}.jpg"
        sheet.save(output,quality=92)
        comparisons[action].append(output)
stats=[]
for (robot,action),(folder,d) in cases.items():
    frames=d["frames"];contact=[];extension=[];shifts=[]
    for f in frames:
        contact.extend((v,f["file"],k) for k,v in f.get("contacts",{}).items())
        extension.extend((v["extension"],f["file"],v["side"]) for v in f.get("links",[]) if isinstance(v.get("extension"),(int,float)))
        shifts.append((abs(f.get("pose",{}).get("shiftX",0)),f["file"]))
    stats.append({"character":robot,"action":action,"frames":len(frames),"phases":len(set(f["phase"] for f in frames)),
        "boundaryEvidenceQualified":d.get("boundaryEvidenceQualified"),
        "maxContactResidual":max(contact,default=None),"maxLinkExtension":max(extension,default=None),"maxBodyShift":max(shifts,default=None),
        "location":str(folder.relative_to(root))})
(root/"triage.json").write_text(json.dumps(stats,indent=2)+"\n")
# Lightweight static gallery, no server, network or scripts.
e=html.escape
parts=["<!doctype html><meta charset=utf-8><title>Agent Visualizer Audit</title><style>body{background:#151a20;color:#e8eef4;font:16px system-ui;margin:32px}a{color:#8fd6ff}img{max-width:320px;width:100%;border:1px solid #43505c;border-radius:6px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}.tile{padding:12px;background:#222a32;border-radius:8px}summary{cursor:pointer;font-weight:600;margin:12px 0}</style><h1>Agent Visualizer — visual audit</h1><p>Actual controlled Chromium renders. Review every action; the geometry metrics are triage only.</p>"]
parts.append("<h2>Cross-cast phase comparisons</h2>")
for action,files in comparisons.items():
    parts.append(f"<details><summary>{e(action)} — {len(files)} phases</summary><div class=grid>")
    for f in files:
        rel=e(str(f.relative_to(root)),quote=True)
        parts.append(f'<div class=tile><a href="{rel}"><img loading=lazy src="{rel}"><br>{e(f.stem)}</a></div>')
    parts.append("</div></details>")
for robot in cast:
    parts.append(f"<h2>{e(robot)}</h2>")
    for (r,action),(folder,d) in cases.items():
        if r!=robot:continue
        parts.append(f"<details><summary>{e(action)} — {len(d['frames'])} frames</summary><div class=grid>")
        for f in sorted((folder/"sheets").glob("*.jpg")):
            rel=e(str(f.relative_to(root)),quote=True)
            parts.append(f'<div class=tile><a href="{rel}"><img loading=lazy src="{rel}"><br>{e(f.stem)}</a></div>')
        for frame in d["frames"]:
            f=folder/frame["file"];rel=e(str(f.relative_to(root)),quote=True)
            parts.append(f'<div class=tile><a href="{rel}"><img loading=lazy src="{rel}"><br>{e(frame["file"]+" "+frame["phase"])}</a></div>')
        parts.append("</div></details>")
(root/"index.html").write_text("\n".join(parts))
print(f"Indexed {len(cases)} cases, {sum(s['frames'] for s in stats)} frames, {sum(map(len,comparisons.values()))} cross-cast phase sheets.")
