"""Measure Sonny's actual recorded toy/lip separation and mathematical reach to the mouthpiece."""
from pathlib import Path
import hashlib,json,math
from PIL import Image,ImageDraw
import subprocess
root=Path('evidence/c20/visual');case=root/'extended-matrix'/'nexus-observatory-local-normal';out=root/'blower-reach-study';out.mkdir(exist_ok=True)
reg=json.loads(Path('cast-registration.json').read_text())['characters']['nexus'];spec=reg['right'];scale=reg['scale']
receipt=json.loads((case/'receipt.json').read_text());base=receipt['appearance']['anchors'];neck=base['sceneNeck'];shoulder=base['rightShoulder']
mouth=(neck['x'],neck['y']+(192-reg['neck'][1])*scale);target=(mouth[0]+24,mouth[1]);upper=math.dist(spec[0],spec[1])*scale;lower=math.dist(spec[1],spec[2])*scale
def residual(x,y,angle):
    dx,dy=[(spec[2][j]-spec[3][j])*scale for j in (0,1)];a=math.radians(angle);w=(x+dx*math.cos(a)-dy*math.sin(a),y+dx*math.sin(a)+dy*math.cos(a))
    dist=math.dist(w,(shoulder['x'],shoulder['y']));return max(0,dist-upper-lower,abs(upper-lower)-dist)
tests=[]
for angle in (40,60,80,100,120,145,160):
    pts=[(864,593.16,0),(neck['x']+20,neck['y']+135,100),(neck['x']-3,neck['y']+48,145),(*target,angle)]
    errors=[]
    for k in range(73):
        x=k/24;j=min(2,math.floor(x));s=x-j;e=s*s*(3-2*s);p=[pts[j][n]+(pts[j+1][n]-pts[j][n])*e for n in range(3)];errors.append(residual(*p))
    tests.append(dict(endpointAngle=angle,peakMiss=max(errors),endpointMiss=errors[-1]))
idx=json.loads((root/'decoded'/case.name/'frames.json').read_text());refs=[r for r in idx if r['act']=='blower'];rows=[json.loads(l) for l in (case/'states.ndjson').read_text(encoding='utf8').splitlines()]
sel=[refs[round((len(refs)-1)*u)] for u in (.08,.24,.37,.48,.64,.80)]
ids=sorted({r['videoFrame'] for r in sel});w,h=receipt['viewport'].values();stage=receipt['stageAtWork']
cmd=['ffmpeg','-v','error','-threads','1','-i',str(case/'workshop.webm'),'-vf','select='+'+'.join('eq(n\\,'+str(i)+')' for i in ids),'-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','pipe:1']
proc=subprocess.Popen(cmd,stdout=subprocess.PIPE);photos={}
sx,sy,sw,sh=stage;box=(round(sx+575*sw/1536),round(sy+55*sh/865),round(sx+1076*sw/1536),round(sy+608*sh/865))
for i in ids:photos[i]=Image.frombytes('RGB',(w,h),proc.stdout.read(w*h*3)).crop(box)
assert proc.wait()==0
cw,ch=photos[ids[0]].size;board=Image.new('RGB',(3*cw,2*(ch+27)),'#172027');d=ImageDraw.Draw(board);obs=[]
for j,r in enumerate(sel):
    row=rows[r['stateID']];kn=row['neck'];gr=row['right']
    mp=(kn[0],kn[1]+(192-reg['neck'][1])*scale*sh/865);toy=(gr[0]-24*sw/1536,gr[1]);gap=math.dist(mp,toy)
    x=j%3*cw;y=j//3*(ch+27);d.text((x+2,y+3),f"{r['videoSeconds']:.2f}s #{r['stateID']}  lip-to-mouthpiece ~{gap:.0f} CSS px",fill='white');board.paste(photos[r['videoFrame']],(x,y+25));obs.append(dict(**r,approximateGapCSSpx=gap))
board.save(out/'sonny-blower-current.jpg',quality=90,optimize=True)
(out/'geometry.json').write_text(json.dumps({'source':receipt['source'],'servedHashes':receipt['servedRuntimeSHA256'],'videoSHA256':receipt['recordingSHA256'],'mouthRegistration':[504,192],'sourceScale':scale,'mouthAtNeutral':mouth,'gripTargetForToyMouthpiece':target,'existingToyMouthpieceOffset':[-24,0],'tolerance':2,'nativeFrames':obs,'reachTests':tests,'scope':'Neutral front-face registration projected at captured scene neck. Mathematical endpoint/path reach does not test clearance or silhouette of an alternative.'},indent=1))
print(tests,[(r['videoSeconds'],round(r['approximateGapCSSpx'],1)) for r in obs])
