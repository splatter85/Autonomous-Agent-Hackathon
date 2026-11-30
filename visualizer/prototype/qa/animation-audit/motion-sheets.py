"""Extract reviewable real-time filmstrips from the audit's actual encoded videos."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

p=argparse.ArgumentParser()
p.add_argument("root",type=Path)
p.add_argument("--fps",type=float,default=4)
args=p.parse_args()
if not 1<=args.fps<=12:
    raise SystemExit("Choose 1 through 12 extracted frames per second.")
ffmpeg=os.environ.get("FFMPEG_PATH") or shutil.which("ffmpeg")
if not ffmpeg:
    raise SystemExit("Set FFMPEG_PATH to the existing ffmpeg executable.")
font_path=Path("C:/Windows/Fonts/arial.ttf")
font=ImageFont.truetype(str(font_path),17) if font_path.exists() else ImageFont.load_default()
records=[]
for metadata in sorted(args.root.glob("motion/*/motion.json")):
    data=json.loads(metadata.read_text(encoding="utf-8"))
    folder=metadata.parent; video=folder/data["video"]
    frames=folder/"video-frames"; frames.mkdir(exist_ok=True)
    subprocess.run([ffmpeg,"-v","error","-i",str(video),"-vf",f"fps={args.fps}","-frames:v","2400",
        "-y",str(frames/"%05d.png")],check=True)
    files=sorted(frames.glob("*.png"))
    sheets=[]
    for start in range(0,len(files),16):
        chunk=files[start:start+16]
        canvas=Image.new("RGB",(1600,((len(chunk)+3)//4)*278),"#172321"); draw=ImageDraw.Draw(canvas)
        for i,file in enumerate(chunk):
            image=Image.open(file).convert("RGB"); image.thumbnail((400,250),Image.Resampling.LANCZOS)
            x=(i%4)*400;y=(i//4)*278
            draw.text((x+6,y+4),f"{data['character']}  {(start+i)/args.fps:.2f}s of encoded video",font=font,fill="white")
            canvas.paste(image,(x+(400-image.width)//2,y+28))
        dest=folder/f"motion-sheet-{start//16+1:02}.jpg";canvas.save(dest,quality=90);sheets.append(dest.name)
    records.append({"event":data["id"],"character":data["character"],"room":data["room"],
        "video":str(video),"videoSha256":hashlib.sha256(video.read_bytes()).hexdigest(),
        "fps":args.fps,"frames":len(files),"sheets":sheets,"settled":data.get("settled"),"truncated":data.get("truncated"),
        "method":"Frames decoded from the actual encoded native recording; labels are video elapsed time, including page preparation.",
        "reviewStatus":"UNREVIEWED"})
(args.root/"motion-index.json").write_text(json.dumps(records,indent=2)+"\n",encoding="utf-8")
print(f"{len(records)} native recordings, {sum(x['frames'] for x in records)} decoded frames")
