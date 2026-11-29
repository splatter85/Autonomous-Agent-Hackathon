"""Extract compact native-size views from the controlled sequence contact sheets; retain exact tile references."""
from pathlib import Path
from PIL import Image,ImageDraw
import json,math
BASE=Path('evidence/c20/visual/supplemental-a61');out=BASE/'review';out.mkdir(exist_ok=True)
C=['aureus','nexus','atlas','pixel'];ledger=[]
def board(name,section,groups,columns=4,wide=False):
    receipt=BASE/section/'receipt.json'
    if not receipt.exists():return
    a=json.loads(receipt.read_text());samples=a['samples'];selected=[]
    for label,at in groups:
        matches=[s for s in samples if s['label']==label]
        if not matches:continue
        if isinstance(at,str):
            if at=='active':r=max(matches,key=lambda x:len(x['art']))
            elif at=='drowsy':r=next((x for x in matches if x['expression']=='sleepy' or x.get('blink',0) and 'doz' in x['phase'].lower()),matches[len(matches)//2])
            elif at=='wake':r=next((x for x in matches if any(t.get('idleWake') for t in x['art'])),matches[round(len(matches)*.74)])
            else:r=matches[-1]
        else:r=min(matches,key=lambda x:abs(x['elapsedMs']-at))
        selected.append(r)
    if not selected:return
    h=289 if wide else 213
    sheet=Image.new('RGB',(325*columns,math.ceil(len(selected)/columns)*h),'#182229');d=ImageDraw.Draw(sheet)
    for i,r in enumerate(selected):
        x=i%columns*325;y=i//columns*h;offset=r['tile'];tx=offset%3*327;ty=offset//3*350
        with Image.open(BASE/section/r['sheet']) as im:
            d.text((x+2,y+1),f"{r['label']} {r['elapsedMs']/1000:.2f}s",fill='white')
            if wide:
                a=im.crop((tx,ty+33,tx+321,ty+158));a.thumbnail((200,76));sheet.paste(a,(x,y+22))
            sheet.paste(im.crop((tx,ty+160,tx+321,ty+345)),(x,y+(99 if wide else 23)))
        ledger.append(dict(board=name+'.jpg',section=section,sheet=r['sheet'],tile=r['tile'],label=r['label'],elapsedMs=r['elapsedMs'],pose=r['expression'],art=r['art']))
    sheet.save(out/(name+'.jpg'),quality=90,optimize=True)
for group,values in [('expressions-a',['neutral','focused','curious','happy','concerned']),('expressions-b',['sleepy','surprised','delighted','determined','wake']),('view',['left','front','right','working','thinking']),('preset',['rest','thinking','working','relaxed']),('gaze',['left','right','up','down','center'])]:
    key='expression' if group.startswith('expressions') else group
    board(group,'idle',[(c+'-'+key+'-'+s,'last') for s in values for c in C])
for kind,duration in [('thumbs',2800),('popper',3400),('blower',3800),('desk-pop',4000),('fireworks',4800)]:
    board('gesture-'+kind,'gestures',[(c+'-gesture-'+kind,int(duration*q)) for q in (.10,.32,.50,.75,.98) for c in C])
for c,k,w in [('pixel','spontaneous',85),('nexus','alarm',100),('atlas','bird',85),('aureus','spontaneous',109)]:
    group=c+'-doze-'+k
    board('idle-'+c,'idle',[(group,x) for x in ['drowsy',int(w*1000-1056),int(w*1000-512),'wake',int(w*1000+512),'last']],3)
for label,pts in [('passer-one',[480,2080,3520,4800,6240,7800]),('passer-two',[480,2080,3520,4800,6240,7800]),('coffee',[1600,4800,8800,13920,20160,24480]),('birthday',[2400,7520,13120,21600,35520,43520]),('desk-pop',[320,1120,1760,2080,2720,4160])]:
    board('office-'+label,'office',[(label,t) for t in pts],3,True)
board('queue-and-glances','queue',[('atlas-working-arrivals',t) for t in (0,800,2080,3360,5120,8000,12000,15840,19040)],3,True)
(out/'tiles.json').write_text(json.dumps(ledger,indent=1));print(len(ledger),'indexed photos')
