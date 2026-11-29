from pathlib import Path
from PIL import Image,ImageChops,ImageStat
import json, subprocess, statistics
base=Path('evidence/c20/visual')
def still(filename):
    r=subprocess.check_output(['ffmpeg','-threads','1','-v','error','-ss','3','-i',str(filename),'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
    return Image.frombytes('RGB',(1600,1000),r).convert('L')
def measure(prefix,save=True):
    a=still(base/'blower-native-stock-a61'/prefix/'workshop.webm');b=still(base/'blower-native-final-49c'/prefix/'workshop.webm')
    boxes=[(75,265,280,570),(1000,275,1260,520),(80,715,290,850),(1000,745,1250,885)]
    results=[]
    for zoom in (-.002,-.001,0,.001,.002):
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                metrics=[]
                for x,y,r,bot in boxes:
                    sx=1+zoom;ox=dx+(x-675)*zoom;oy=dy+(y-565)*zoom
                    z=b.transform((r-x,bot-y),Image.Transform.AFFINE,(sx,0,x+ox,0,sx,y+oy),resample=Image.Resampling.BILINEAR)
                    metrics.append(ImageStat.Stat(ImageChops.difference(z,a.crop((x,y,r,bot)))).mean[0])
                results.append({'scaleDelta':zoom,'dx':dx,'dy':dy,'meanAbsLumaDifference':sum(metrics)/4,'regions':metrics})
    results.sort(key=lambda r:r['meanAbsLumaDifference']);print(prefix,results[:2],flush=True)
    assert (results[0]['scaleDelta'],results[0]['dx'],results[0]['dy'])==(0,0,0)
    return {'staticRegionsVideoPx':boxes,'testedScaleDeltas':[-.002,-.001,0,.001,.002],'offsetGridVideoPx':[-1,0,1],'bestFit':results[0],'secondBestFit':results[1],'method':'Frozen photographic fittings and tabletop on four sides. Compare mean absolute luminance error under 45 scale and translation alternatives using like-for-like mounted source captures at 3s. Exact identity is required for the common stock-coordinate crop.'}
if __name__=='__main__':
    out=base/'blower-native-comparison-49c'
    results={c:measure(c) for c in ('aureus','nexus','atlas','pixel')}
    (out/'static-raster-registration.json').write_text(json.dumps(results,indent=1))
