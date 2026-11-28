"""Compare paired actual native frames around note staging and hat placement at the same phase."""
import argparse,io,json,math,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
try:F=ImageFont.truetype('consola.ttf',13)
except OSError:F=ImageFont.load_default()
def snap(case,decoded,mode):
    receipt=json.loads((case/'receipt.json').read_text(encoding='utf8'));stream=decoded/'frames.json'
    idx=json.loads(stream.read_text(encoding='utf8'));rows=[json.loads(l) for l in (case/'states.ndjson').read_text(encoding='utf8').splitlines()]
    if mode=='note':
        tasks=[('initial intake setup','Assignment capsule travelling',.1),('edge secured','Lifting and reading',.35),('paper set down','Lowering the sheet',.8),('writing','Writing with the nib',.55),('pen returned','Returning the pen',.82),('rear edge approach','Taking the sheet',.08),('grip closing','Taking the sheet',.82),('note now hand-held','Carrying the sheet to review',.04),('visible separation','Carrying the sheet to review',.25),('at review pile','Carrying the sheet to review',.9),('result still on desk','Retrieving the empty',.80)]
        chosen=[(name,(fs:=[f for f in idx if f['act']=='work' and pat.lower() in f['phase'].lower()])[round((len(fs)-1)*q)]) for name,pat,q in tasks]
        bounds=(545,485,1120,725)
    else:
        chosen=[]
        for act,times in [('hat',[1.55,2.08,2.4,2.72,3.04,3.36,3.68,4.16,4.8,5.55,5.80,6.10,6.40,7.35]),('hat-stop-before',[2.15]),('hat-stop-after',[.27])]:
            start=next(s['ms'] for s in rows if s['act']==act);g=[f for f in idx if f['act']==act]
            for t in times:chosen.append((f'{act} +{t:.2f}s',min(g,key=lambda f:abs(rows[f['stateID']]['ms']-start-1000*t))))
        bounds=(498,20,1120,500)
    frameIDs=sorted({r['videoFrame'] for _,r in chosen});movie=case/'workshop.webm'
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',movie]));w,h=info['streams'][0]['width'],info['streams'][0]['height']
    expr='+'.join('eq(n\\,'+str(f)+')' for f in frameIDs)
    proc=subprocess.Popen(['ffmpeg','-v','error','-threads','2','-i',str(movie),'-vf','select='+expr,'-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
    atlas={}
    s=receipt['stageAtWork'];box=tuple(round(s[j%2]+k*s[2+j%2]/(1536,865)[j%2]) for j,k in enumerate(bounds))
    for frame in frameIDs:
        raw=proc.stdout.read(w*h*3);assert len(raw)==w*h*3
        atlas[frame]=Image.frombytes('RGB',(w,h),raw).crop(box)
    assert proc.wait()==0
    shots=[]
    for label,r in chosen:
        s=rows[r['stateID']];shots.append(dict(label=label,pts=r['videoSeconds'],id=s['id'],phase=r['phase'],held=s['held'],hat=s['hat'],counts=s['counts'],crop=box,image=atlas[r['videoFrame']]))
    return shots,dict(head=receipt['source'],files=receipt.get('servedRuntimeSHA256',{}),videoSHA256=receipt['recordingSHA256'])
def main(before,bd,after,ad,mode,out):
    case=before.name;out.mkdir(parents=True,exist_ok=True)
    left,a=snap(before,bd,mode);right,b=snap(after,ad,mode)
    assert len(left)==len(right)
    index=[];w,h=left[0]['image'].size
    for j in range(0,len(left),5):
        block=list(zip(left[j:j+5],right[j:j+5]));sheet=Image.new('RGB',(2*w,(h+47)*len(block)),'#172027');draw=ImageDraw.Draw(sheet)
        for row,pair in enumerate(block):
            for column,r in enumerate(pair):
                x=column*w;y=row*(h+47)
                draw.text((x+3,y+2),('BEFORE  ' if column==0 else 'AFTER   ')+r['label'],font=F,fill='white')
                draw.text((x+3,y+18),f"{r['pts']:.2f}s #{r['id']}   "+(str(r['hat']) if mode=='hat' else str(r['held'])),font=F,fill='#b6dada')
                sheet.paste(r['image'],(x,y+42))
            index.append([{k:v for k,v in r.items() if k!='image'} for r in pair])
        sheet.save(out/(mode+'-'+str(j//5+1)+'.jpg'),quality=90,optimize=True)
    (out/(mode+'.json')).write_text(json.dumps({'case':case,'before':a,'after':b,'pairs':index},indent=1),encoding='utf8')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('before',type=Path);a.add_argument('before_decoded',type=Path);a.add_argument('after',type=Path);a.add_argument('after_decoded',type=Path);a.add_argument('mode',choices=['note','hat']);a.add_argument('out',type=Path);v=a.parse_args();main(v.before,v.before_decoded,v.after,v.after_decoded,v.mode,v.out)
