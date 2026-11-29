"""Cross-outcome native-size contact crops, from the already decoded canonical movies."""
import argparse,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
try:FONT=ImageFont.truetype('consola.ttf',12)
except OSError:FONT=ImageFont.load_default()
W,H=304,183
PHASES={
  'intake-and-work':[('Arrival','Assignment capsule travelling',.65),('Printer','intake prints',.5),('Approach','Reaching for the edge',.60),
    ('Edge secured','Lifting and reading',.15),('Held read','Lifting and reading',.83),('Laydown','Lowering the sheet',.65),('Pen pickup','Picking up the pen',.72),
    ('Working gaze','Considering the assignment',.45),('Writing','Writing with the nib',.63),('Pen returned','Returning the pen',.80)],
  'review-and-send':[('Pass flagged sheet','Passing the flagged',.80),('Local result','Placing the completed result',.74),('Rear edge pickup','Taking the sheet by its rear edge',.72),
    ('Review filing','Carrying the sheet to review',.80),('Below desk','Retrieving the empty',.82),('Lift above desk','Lifting the empty',.85),('Open cap','unscrewing its cap',.6),
    ('Winding','Folding and rolling',.65),('Loading','Sliding the result',.65),('Close carrier','Closing the carrier',.84),
    ('Reach outlet','Carrying the closed capsule',.82),('Tube rim','travelling inside the outbound',.18),('Settled','At rest',.50)]
}
def make(root,out):
    out.mkdir(exist_ok=True)
    for cast in ('aureus','nexus','atlas','pixel'):
        paths={}
        for p in root.glob(cast+'-*'):
            bits=p.name.split('-')
            if (p/'media.json').exists():paths[bits[2]]=p
        for category,phases in PHASES.items():
            if len(paths)!=4:continue
            for first in range(0,len(phases),7):
                ps=phases[first:first+7];canvas=Image.new('RGB',(W*4,H*len(ps)+20),'#182128');d=ImageDraw.Draw(canvas)
                for col,outcome in enumerate(('dispatch','local','review','split')):
                    p=paths[outcome];idx=json.loads((p/'frames.json').read_text(encoding='utf8'))
                    d.text((col*W+3,2),cast+'    '+outcome,font=FONT,fill='white')
                    for j,(label,pattern,q) in enumerate(ps):
                        x=col*W;y=20+j*H
                        frames=[r for r in idx if pattern.lower() in r['phase'].lower() and r['act']==('settled' if label=='Settled' else 'work')]
                        if not frames:d.text((x+4,y+4),label+'   (route omits)',font=FONT,fill='#98a9aa');continue
                        r=frames[round((len(frames)-1)*q)];i=r['tile'];tx=i%2*565+263;ty=i//2*191+36
                        with Image.open(p/r['sheet']) as im:piece=im.crop((tx,ty,tx+300,ty+151))
                        d.text((x+3,y+2),f"{label}   {r['videoSeconds']:.2f}s   #{r['stateID']}",font=FONT,fill='white')
                        canvas.paste(piece,(x,y+24))
                canvas.save(out/f'{cast}-{category}-{first//7+1}.jpg',quality=88,optimize=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('decoded',type=Path);a.add_argument('out',type=Path);v=a.parse_args();make(v.decoded,v.out)
