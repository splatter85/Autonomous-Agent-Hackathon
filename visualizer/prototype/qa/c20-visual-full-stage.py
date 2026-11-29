"""Export native 1:1 full-stage photographs from the archived C20 video frames."""
import argparse,hashlib,io,json,subprocess
from pathlib import Path
from PIL import Image
def extract(root):
    for case in sorted((root/'extended-matrix').glob('*-dispatch-normal')):
        movie=case/'workshop.webm';dest=root/'decoded'/case.name
        if not movie.is_file() or not (dest/'frames.json').exists():continue
        receipt=json.loads((case/'receipt.json').read_text(encoding='utf8'))
        refs=json.loads((dest/'frames.json').read_text(encoding='utf8'))
        states=[json.loads(l) for l in (case/'states.ndjson').read_text(encoding='utf8').splitlines()]
        out=[]
        for label,phase,q in [('reading','Lifting and reading',.74),('writing','Writing with the nib',.63),('loading','Sliding the result',.55),('outlet','travelling inside the outbound',.18)]:
            eligible=[r for r in refs if r['act']=='work' and phase.lower() in r['phase'].lower()]
            r=eligible[round((len(eligible)-1)*q)];x,y,w,h=states[r['stateID']]['stage']
            filt='select=eq(n\\,'+str(r['videoFrame'])+'),crop='+str(w)+':'+str(h)+':'+str(x)+':'+str(y)+':exact=1'
            jpg=subprocess.check_output(['ffmpeg','-v','error','-threads','2','-i',str(movie),'-vf',filt,'-frames:v','1','-f','image2pipe','-c:v','mjpeg','-q:v','2','pipe:1'])
            f=dest/('full-'+label+'.jpg');f.write_bytes(jpg)
            im=Image.open(io.BytesIO(jpg));assert im.size==(w,h),im.size
            out.append({**r,'file':f.name,'stageCrop':[x,y,w,h],'imageSHA256':hashlib.sha256(jpg).hexdigest()})
        (dest/'full-stage.json').write_text(json.dumps({'videoSHA256':receipt['recordingSHA256'],'source':receipt['source'],'shots':out},indent=1),encoding='utf8')
        print(case.name,len(out),flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);extract(a.parse_args().root)
