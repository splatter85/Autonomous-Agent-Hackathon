"""Compare matching native phase fractions in the original and revised C-3PO run."""
import argparse,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
TW,TH=565,191
try:font=ImageFont.truetype('consola.ttf',15)
except OSError:font=ImageFont.load_default()
def take(root,phase,fraction):
    index=json.loads((root/'frames.json').read_text(encoding='utf8'))
    group=[r for r in index if r['act']=='work' and phase.lower() in r['phase'].lower()]
    if not group:raise ValueError(phase)
    row=group[round((len(group)-1)*fraction)]
    with Image.open(root/row['sheet']) as im:
        i=row['tile'];x=i%2*TW;y=i//2*TH
        return row,im.crop((x+263,y+36,x+563,y+187))
def main(old,new,target):
    points=[('Approach','Reaching for the edge',.50),('Just before handoff','Reaching for the edge',.98),
      ('Newly owned','Lifting and reading',.06),('Read hold','Lifting and reading',.86),
      ('Laydown','Lowering the sheet',.69),('Just before release','Lowering the sheet',.98),
      ('Released / open','Picking up the pen',.32),('Writing','Writing with the nib',.52)]
    canvas=Image.new('RGB',(850,len(points)*178+27),'#142027');d=ImageDraw.Draw(canvas)
    d.text((0,4),'C-3PO   |   original',font=font,fill='white');d.text((428,4),'revised',font=font,fill='white')
    receipt=[]
    for line,(label,phase,fraction) in enumerate(points):
        pair=[]
        for col,root in enumerate((old,new)):
            row,photo=take(root,phase,fraction);x=col*425;y=27+line*178
            d.text((x+4,y),f"{label}   {row['videoSeconds']:.2f}s  state {row['stateID']}",font=font,fill='white')
            canvas.paste(photo,(x+4,y+23));pair.append(dict(label=label,**row))
        receipt.append(pair)
    canvas.save(target,quality=92,optimize=True)
    target.with_suffix('.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('original',type=Path);a.add_argument('revised',type=Path);a.add_argument('output',type=Path);r=a.parse_args();main(r.original,r.revised,r.output)
