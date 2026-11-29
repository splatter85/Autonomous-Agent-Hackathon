"""Assemble chronological native local-act inspection panels using signed video-state rows."""
import argparse,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
try: FONT=ImageFont.truetype('consola.ttf',12)
except OSError:FONT=ImageFont.load_default()
def make(root):
    out=root/'decoration-panels';out.mkdir(exist_ok=True)
    requests={'idle-support':('idle',[1.8,4,7.8,9.6,11.4,13.2,15,16.6,18.4]),'idle-pen':('idle',[30.5,31.2,32.5,33.4,34.2,34.8,35.4,36.1,36.7,37.3,38.1,39.4]),
      'hat':('hat',[.32,1.6,2.08,2.4,2.72,3.04,3.36,3.68,4.16,4.8,5.76,6.4,6.88,7.36,8.16]),'mid-hat-stop':('hat-stop-before',[1.28,1.92,2.18]),'stop-released':('hat-stop-after',[.08,.24,.40])}
    for p in sorted((root/'decoded').glob('*-local-normal')):
        if not(p/'frames.json').exists():continue
        cast=p.name.split('-')[0];folder=out/cast;folder.mkdir(exist_ok=True)
        states=[json.loads(l) for l in (root/'extended-matrix'/p.name/'states.ndjson').read_text(encoding='utf8').splitlines()]
        frames=json.loads((p/'frames.json').read_text(encoding='utf8'))
        extra={'aureus':'popper','atlas':'thumbs','nexus':'blower','pixel':'fireworks'}[cast]
        for name,(act,times) in {**requests,extra:(extra,[.16,.48,.8,1.12,1.44,1.76,2.08,2.40,2.72,3.04,3.36])}.items():
            seq=[r for r in frames if r['act']==act]
            if not seq:continue
            zero=next(s['ms'] for s in states if s['act']==act)
            picked=[]
            for t in times:
                r=min(seq,key=lambda r:abs(states[r['stateID']]['ms']-zero-t*1000))
                if not picked or r!=picked[-1]:picked.append(r)
            w,h,cols=306,183,3
            board=Image.new('RGB',(w*cols,h*((len(picked)+cols-1)//cols)),'#182127');d=ImageDraw.Draw(board)
            manifest=[]
            for i,r in enumerate(picked):
                row=states[r['stateID']];x=i%cols*w;y=i//cols*h
                d.text((x+2,y+1),f"{r['videoSeconds']:.2f}s #{r['stateID']} {row['hat'] or '-'} support {int(row['support'])}",font=FONT,fill='white')
                d.text((x+2,y+16),f"{act} +{(row['ms']-zero)/1000:.2f}s    "+str(row.get('expression','')),font=FONT,fill='#b4d5da')
                tile=r['tile'];tx=tile%2*565+263;ty=tile//2*191+36
                with Image.open(p/r['sheet']) as im:board.paste(im.crop((tx,ty,tx+300,ty+151)),(x,y+32))
                manifest.append({**r,'elapsedMs':round(row['ms']-zero,2),'hatOwner':row['hat'],'rightSupport':row['support'],'armScale':row['armScale']})
            board.save(folder/(name+'.jpg'),quality=90,optimize=True)
            (folder/(name+'.json')).write_text(json.dumps(manifest,indent=1),encoding='utf8')
        print(cast,flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);make(a.parse_args().root)
