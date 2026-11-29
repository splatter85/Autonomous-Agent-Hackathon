"""Decode original native Chrome media and correlate its painted frame IDs to the state ledger."""
import argparse
import json
import math
import shutil
import subprocess
import time
from collections import Counter
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROWS, COLS=5,2
TW,TH=565,191
try: FONT=ImageFont.truetype("consola.ttf",13)
except OSError:FONT=ImageFont.load_default()

def tag(im):
    vals=[sum(im.getpixel((i*8+4,5)))//3 for i in range(18)]
    if vals[0]<220 or vals[1]>35 or any(35<v<220 for v in vals):return None
    return sum(1<<i for i,v in enumerate(vals[2:]) if v>=220)

def focus(row):
    p=row['phase'].lower();prop=row['props'];held=row['held'];act=row['act']
    if row.get('idlePen') or (act=='idle' and 'pen' in p):return prop.get('pen') or row['right']
    if act.startswith('hat') or act=='idle':
        if row['neck'] and row['right']:
            n,h=row['neck'],row['right']
            return (n[0]+h[0])//2,(n[1]+h[1])//2
    def scene_point(u,v):
        x,y,w,h=row['stage'];return (x+w*u/1536,y+h*v/865)
    def middle(a,b):
        if a and b:return ((a[0]+b[0])/2,(a[1]+b[1])/2)
        return a or b
    if act=='fireworks':return scene_point(1032,214)
    if act in ('popper','thumbs') or act.startswith('blower'):return row['right']
    if 'assignment capsule' in p:return prop.get('incoming') or scene_point(235,350)
    if 'intake prints' in p or 'reaching for the edge' in p:return prop.get('paper') or scene_point(364,577)
    if 'taking the sheet by its rear edge' in p:return prop.get('note') or prop.get('paper') or row['right']
    if 'passing the flagged' in p:return prop.get('paper') or middle(row['left'],row['right'])
    if 'setting the cap' in p or 'picking up the cap' in p:return prop.get('cap') or row['left']
    if 'folding and rolling' in p:return prop.get('paper') or row['left']
    if 'aligning' in p or 'sliding the result' in p:return middle(prop.get('paper'),prop.get('capsule')) or row['left']
    if 'placing the completed' in p:return prop.get('paper') or row['right']
    if 'travelling inside' in p:return prop.get('capsule') or row['right']
    if 'carrying the sheet to review' in p:
        if 'paper' in held:return row[held['paper']]
        if 'note' in held:return row[held['note']]
        x,y,w,h=row['stage'];return x+round(w*1033/1536),y+round(h*655/865)
    if 'retrieving the empty' in p:return row['right']
    if 'writing' in p or 'pen' in p:return prop.get('pen') or row['right']
    if 'load' in p or 'carrier' in p or 'cap' in p or 'roll' in p:
        return prop.get('capsule') or prop.get('paper') or row['right']
    if 'read' in p and row['neck'] and prop.get('paper'):
        n,h=row['neck'],prop['paper']; return (h[0]*2+n[0])//3,(h[1]*2+n[1])//3
    if 'paper' in held:return row.get(held['paper']) or prop.get('paper')
    return prop.get('paper') or row['left']

def crop(im,row):
    x,y,w,h=row['stage']
    scene=im.crop((x,y,x+w,y+h))
    px,py=focus(row) or (x+w//2,y+h//2)
    nw,nh=300,151
    left=min(max(round(px)-nw//2,x),x+w-nw);top=min(max(round(py)-nh//2,y),y+h-nh)
    return scene,im.crop((left,top,left+nw,top+nh))

def tile(im,row,ts):
    scene,contact=crop(im,row)
    view=Image.new("RGB",(TW,TH),"#172027");d=ImageDraw.Draw(view)
    scene.thumbnail((261,151),Image.Resampling.LANCZOS);view.paste(scene,(0,36))
    view.paste(contact,(263,36))
    occ=",".join(k+"="+v for k,v in row["held"].items()) or ("idle pen=right" if row.get("idlePen") else "-")
    if row.get('pressurePlate') is not None:occ=f"pump {row['pressurePlate']} {row.get('owner')}"
    title="%06.2fs  %s  %s"%(ts,row['act'],row['phase'])
    d.text((3,1),title,font=FONT,fill="white")
    d.text((3,18),"held "+occ+"   R,C,D,V,Q "+",".join(map(str,row["counts"]))+"  #" +str(row['id']),font=FONT,fill="#b4d5da")
    return view

def sheet(tiles,path,cols=COLS):
    s=Image.new('RGB',(TW*cols,TH*math.ceil(len(tiles)/cols)),'#12191d')
    for i,t in enumerate(tiles):s.paste(t,((i%cols)*TW,(i//cols)*TH))
    s.save(path,quality=86,optimize=True)
def decode(case, target):
    src=case/'workshop.webm'
    telemetry=[json.loads(line) for line in (case/'states.ndjson').read_text(encoding='utf8').splitlines()]
    dest=target/case.name;dest.mkdir(parents=True,exist_ok=False)
    media=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
      'stream=width,height,r_frame_rate,codec_name:format=duration','-of','json',src],text=True))
    stream=media['streams'][0];w,h=stream['width'],stream['height']
    a,b=map(int,stream['r_frame_rate'].split('/'));fps=a/b
    if fps!=25:raise ValueError('Unexpected video rate '+str(fps))
    times=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp_time','-of','csv=p=0',src],text=True)
    pts=[float(s.split(',')[0]) for s in times.splitlines() if s.split(',')[0].strip()]
    proc=subprocess.Popen(['ffmpeg','-v','error','-threads','2','-i',str(src),'-vf','select=not(mod(n\\,2))','-fps_mode','passthrough',
        '-f','rawvideo','-pix_fmt','rgb24','pipe:1'],stdout=subprocess.PIPE)
    seq=[];phase_groups={};counts=Counter();chron=[];n=0;previous=-1;repeats=0;bad=[];page=1;stamped=0
    while True:
        raw=proc.stdout.read(w*h*3)
        if not raw:break
        if len(raw)!=w*h*3:raise EOFError('Short decoded frame')
        im=Image.frombytes('RGB',(w,h),raw);z=tag(im);i=n*2;n+=1
        if z is None or z>=len(telemetry):
            if previous>=0:bad.append(i)
            continue
        if z<previous:bad.append(i)
        if z==previous:repeats+=1
        previous=z;row=telemetry[z];stamped+=1
        if row['act']=='setup':continue
        p=row['phase'].lower();critical=any(s in p for s in ('reaching','passing','lifting','picking','rolling','sliding','carrying','closing','setting','retrieving','writing','travelling inside','placing','lowering','taking','holding','aligning')) or row['act'].startswith(('hat','blower')) or row['support'] or row.get('idlePen')
        if not critical and i%4:continue
        ts=pts[i];t=tile(im,row,ts);label=row['act']+' / '+row['phase']
        group=phase_groups.setdefault(label,[]);group.append((ts,z))
        fname='sequence-%03d.jpg'%page
        chron.append(dict(videoFrame=i,videoSeconds=ts,stateID=z,phase=row['phase'],act=row['act'],sheet=fname,tile=len(seq)))
        counts[label]+=1;seq.append(t)
        if len(seq)==ROWS*COLS:sheet(seq,dest/fname);page+=1;seq=[]
    if seq:sheet(seq,dest/('sequence-%03d.jpg'%page))
    if proc.wait():raise RuntimeError('ffmpeg decode failed')
    if not chron:raise ValueError("No frame can be correlated with captured state")
    # Read representative tiles back from the actual chronological sheets, and
    # select the middle of each phase to keep the phase overview compact.
    index={r['stateID']:r for r in chron};overview=[]
    for group in phase_groups.values():
        selected=index[group[len(group)//2][1]]
        with Image.open(dest/selected['sheet']) as im:
            k=selected['tile'];x=k%COLS*TW;y=k//COLS*TH
            overview.append(im.crop((x,y,x+TW,y+TH)))
    for i in range(0,len(overview),12):sheet(overview[i:i+12],dest/('phases-%02d.jpg'%(1+i//12)))
    diffs=[round((b['videoSeconds']-a['videoSeconds'])*1000) for a,b in zip(chron,chron[1:])]
    summary=dict(media=media,decodedFrames=len(pts),decodedEvenFrames=n,stampedEvenFrames=stamped,repeatedStampCount=repeats,
        invalidOrReversedAfterFirst=bad,cadenceMs=dict(Counter(diffs)),chronologicalShots=len(chron),
        phases=counts,source=case.name,sourceSHA256=json.loads((case/'receipt.json').read_text(encoding='utf8'))['recordingSHA256'],
        stageNativePixels=telemetry[0]['stage'][2:],nativeCropPixels=[300,151],transport="Actual WebM playback timestamps and visual 16-bit frame ID painted outside the stage.")
    (dest/'frames.json').write_text(json.dumps(chron,separators=(',',':')),encoding='utf8')
    (dest/'media.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    print(case.name,len(chron),summary['cadenceMs'],len(bad),flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('target',type=Path);ap.add_argument('--case');ap.add_argument('--watch',type=int,help='Wait for this many recorded cases, decoding each once as its signed receipt appears')
    args=ap.parse_args()
    processed=set();deadline=time.monotonic()+2700
    while True:
        for case in sorted(args.source.glob('*')):
            if case.name in processed or (args.case and args.case!=case.name):continue
            if not all((case/f).is_file() for f in ['receipt.json','workshop.webm','states.ndjson']):continue
            prior=args.target/case.name/'media.json'
            if prior.is_file():
                before=json.loads(prior.read_text(encoding='utf8'));receipt=json.loads((case/'receipt.json').read_text(encoding='utf8'))
                if before['sourceSHA256']!=receipt['recordingSHA256'] or not (prior.parent/'frames.json').is_file():
                    raise ValueError('Existing decoded evidence has different or incomplete source: '+str(case))
            else:decode(case,args.target)
            processed.add(case.name)
        if not args.watch or len(processed)>=args.watch:break
        if time.monotonic()>deadline:raise TimeoutError('Missing recordings '+str(processed))
        time.sleep(3)
