"""Native full-stage context plus gesture-specific stable crops from the four recorded local cases."""
from pathlib import Path
import argparse,json,subprocess
from PIL import Image,ImageDraw,ImageFont
try:F=ImageFont.truetype('consola.ttf',12)
except OSError:F=ImageFont.load_default()
def make(root):
    for case in sorted((root/'extended-matrix').glob('*-local-normal')):
        cast=case.name.split('-')[0]
        kind,bounds={'aureus':('popper',(640,285,1115,650)),'nexus':('blower',(638,198,1050,620)),
          'atlas':('thumbs',(655,338,1110,635)),'pixel':('fireworks',(860,85,1230,320))}[cast]
        p=root/'decoded'/case.name
        if not (p/'frames.json').is_file():continue
        rec=json.loads((case/'receipt.json').read_text(encoding='utf8'));refs=[r for r in json.loads((p/'frames.json').read_text(encoding='utf8')) if r['act']==kind]
        rows=[json.loads(l) for l in (case/'states.ndjson').read_text(encoding='utf8').splitlines()]
        sel=[refs[round((len(refs)-1)*u/11)] for u in range(12)]
        frames=sorted(set(r['videoFrame'] for r in sel));movie=case/'workshop.webm';w,h=rec['viewport'].values()
        cmd=['ffmpeg','-v','error','-threads','2','-i',str(movie),'-vf','select='+'+'.join('eq(n\\,'+str(n)+')' for n in frames),
            '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1']
        proc=subprocess.Popen(cmd,stdout=subprocess.PIPE);images={};x,y,sw,sh=rec['stageAtWork']
        box=(round(x+bounds[0]*sw/1536),round(y+bounds[1]*sh/865),round(x+bounds[2]*sw/1536),round(y+bounds[3]*sh/865))
        for n in frames:
            im=Image.frombytes('RGB',(w,h),proc.stdout.read(w*h*3));close=im.crop(box);wide=im.crop((x,y,x+sw,y+sh));wide.thumbnail((330,125),Image.Resampling.LANCZOS);images[n]=[wide,close]
        assert proc.wait()==0;cw,ch=images[frames[0]][1].size;ww=max(334,cw+4);hh=ch+157
        folder=root/'decoration-panels'/cast;folder.mkdir(parents=True,exist_ok=True)
        for start in (0,6):
            board=Image.new('RGB',(ww*3,hh*2),'#172027');d=ImageDraw.Draw(board)
            for j,r in enumerate(sel[start:start+6]):
                x,y=j%3*ww,j//3*hh;wide,close=images[r['videoFrame']];s=rows[r['stateID']]
                d.text((x+3,y+2),f"{cast} {kind}  {r['videoSeconds']:.2f}s #{r['stateID']}",font=F,fill='white')
                board.paste(wide,(x+3,y+23));board.paste(close,(x+2,y+153))
            board.save(folder/(kind+'-native-'+str(start//6+1)+'.jpg'),quality=90,optimize=True)
        (folder/(kind+'-native.json')).write_text(json.dumps({'source':rec['source'],'videoSHA256':rec['recordingSHA256'],'nativeCrop':box,'frames':sel},indent=1),encoding='utf8')
        print(cast,kind,flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);make(ap.parse_args().root)
