"""Make transient independent review strips from C20's actual decoded chronological frames."""
import argparse
import itertools
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def draw_case(path,out):
    rows=json.loads((path/'frames.json').read_text(encoding='utf8'))
    blocks=[(phase,list(group)) for phase,group in itertools.groupby(rows,key=lambda r:r['act']+' / '+r['phase'])]
    font=ImageFont.truetype('consola.ttf',14)
    out.mkdir(parents=True,exist_ok=True)
    def tile(row):
        k=row['tile']
        x=(k%2)*565+263
        y=(k//2)*191+36
        with Image.open(path/row['sheet']) as im:
            return im.crop((x,y,x+300,y+151))
    for ix in range(0,len(blocks),6):
        group=blocks[ix:ix+6]
        canvas=Image.new('RGB',(900,len(group)*190),'#182229')
        d=ImageDraw.Draw(canvas)
        for i,(phase,seq) in enumerate(group):
            y=i*190
            d.text((3,y),phase,font=font,fill='white')
            picks=[seq[min(round(t*(len(seq)-1)),len(seq)-1)] for t in (.12,.5,.88)]
            for j,row in enumerate(picks):
                x=j*300
                d.text((x+3,y+18),f"{row['videoSeconds']:.2f}s  {row['sheet']} #{row['stateID']}",font=font,fill='#badde2')
                canvas.paste(tile(row),(x,y+36))
        canvas.save(out/f'{path.name}-{ix//6+1}.jpg',quality=90)
    print(path.name,len(blocks),'phase intervals',len(rows),'sampled frames')
def summary_case(path,out):
    rows=json.loads((path/'frames.json').read_text(encoding='utf8'))
    phases=[(n,list(gr)) for n,gr in itertools.groupby(rows,key=lambda r:r['act']+' / '+r['phase'])]
    c=Image.new('RGB',(804,((len(phases)+2)//3)*120),'#101e27')
    d=ImageDraw.Draw(c)
    font=ImageFont.truetype('consola.ttf',11)
    for i,(name,seq) in enumerate(phases):
        x=i%3*268
        y=i//3*120
        d.text((x+2,y),name.split(' / ')[1][:39],font=font,fill='white')
        for col,t in enumerate((.18,.82)):
            row=seq[round((len(seq)-1)*t)]
            k=row['tile']
            sx=(k%2)*565+263
            sy=(k//2)*191+36
            with Image.open(path/row['sheet']) as im:
                c.paste(im.crop((sx,sy,sx+300,sy+151)).resize((134,75),Image.Resampling.LANCZOS),(x+col*134,y+18))
            d.text((x+col*134+2,y+95),f"{row['videoSeconds']:.2f}s",font=font,fill='#abcfd8')
    c.save(out/f'{path.name}-summary.jpg',quality=90)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('decoded',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    for case in sorted(args.decoded.iterdir()):
        if (case/'media.json').is_file() and case.name.startswith(('atlas-','pixel-')):
            draw_case(case,args.out)
            summary_case(case,args.out)
