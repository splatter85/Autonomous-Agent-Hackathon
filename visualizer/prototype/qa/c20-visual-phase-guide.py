"""Index native contact pictures for the twenty work-cycle assessment points across four casts."""
import argparse,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
try:F=ImageFont.truetype('consola.ttf',12)
except OSError:F=ImageFont.load_default()
# D/L/R/S select a canonical dispatch, local, direct-review or split actual native timeline.
P=[('01 Intake travel','dispatch','Assignment capsule travelling',.58),('02 Printer tray','dispatch','intake prints',.73),
 ('03 Sheet approach','dispatch','Reaching for the edge',.72),('04 Sheet grip and lift','dispatch','Lifting and reading',.15),
 ('05 Reading hold','dispatch','Lifting and reading',.75),('06 Mat and release','dispatch','Lowering the sheet',.84),
 ('07 Pen pickup','dispatch','Picking up the pen',.83),('08 Pen clear and gaze','dispatch','Considering the assignment',.5),
 ('09 Nib and ink','dispatch','Writing with the nib',.64),('10 Pen return','dispatch','Returning the pen',.78),
 ('11 Direct handoff','review','Passing the flagged',.65),('12 Separate note','split','Carrying the sheet to review',.59),
 ('13 Local placement','local','Placing the completed result',.82),('14 Below desk','dispatch','Retrieving the empty carrier',.72),
 ('15 Lift and uncap','dispatch','Holding the carrier and unscrewing',.78),('16 Cap on desk','split','Setting the cap',.84),
 ('17 Paper roll','split','Folding and rolling',.69),('18 Align and insert','split','Sliding the result',.64),
 ('19 Refit cap','dispatch','Closing the carrier',.78),('20 Outlet release','dispatch','travelling inside the outbound',.13)]
def work(root):
    out=root/'cross-cast';out.mkdir(exist_ok=True);cols=('aureus','nexus','atlas','pixel');allrows=[]
    for start in range(0,len(P),5):
        board=Image.new('RGB',(304*4,183*5),'#172027');draw=ImageDraw.Draw(board);sheet='work-phases-%02d.jpg'%(start//5+1)
        for j,(label,route,pattern,q) in enumerate(P[start:start+5]):
            for i,c in enumerate(cols):
                p=next((root/'decoded').glob(c+'-*-'+route+'-normal'),None)
                if not p or not(p/'frames.json').is_file():continue
                idx=json.loads((p/'frames.json').read_text(encoding='utf8'))
                a=[r for r in idx if r['act']=='work' and pattern.lower() in r['phase'].lower()]
                if not a:raise RuntimeError((p,label,pattern))
                r=a[round((len(a)-1)*q)];t=r['tile'];x=t%2*565+263;y=t//2*191+36
                with Image.open(p/r['sheet']) as im:pic=im.crop((x,y,x+300,y+151))
                bx=i*304;by=j*183;draw.text((bx+2,by),label+'  '+c,font=F,fill='white')
                draw.text((bx+2,by+15),f"{route}   {r['videoSeconds']:.2f}s   #{r['stateID']}",font=F,fill='#c3dee3')
                board.paste(pic,(bx,by+32));allrows.append(dict(label=label,cast=c,route=route,case=p.name,board=sheet,**r))
        board.save(out/sheet,quality=89,optimize=True)
    (out/'phase-index.json').write_text(json.dumps(allrows,indent=1),encoding='utf8');print(len(allrows),'indexed native phase-cast observations',flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);work(a.parse_args().root)
