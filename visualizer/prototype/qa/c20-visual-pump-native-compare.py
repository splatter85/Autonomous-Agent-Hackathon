"""Match original 25fps WebM stamps and identical fixed stage/cast crops across stock and final native pump trials."""
import argparse,hashlib,json,subprocess,statistics,runpy
from pathlib import Path
from PIL import Image,ImageDraw
def native(case):
    cert=json.loads((case/'receipt.json').read_text());video=case/'workshop.webm';assert hashlib.sha256(video.read_bytes()).hexdigest()==cert['recordingSHA256']
    rows=[json.loads(l) for l in (case/'states.ndjson').read_text().splitlines()]
    calibration=runpy.run_path(str(Path(__file__).with_name('c20-visual-raster-calibration.py')))['calibration'](case)
    trace=[{'frame':n,'pts':t,'sid':sid,'row':rows[sid]} for n,t,sid in calibration['frames']]
    (case/'raster-calibration.json').write_text(json.dumps(calibration,separators=(',',':')))
    cert['rasterCalibration']={k:v for k,v in calibration.items() if k!='frames'}
    legit=[v for v in trace if v['row']['act']=='blower' and v['row']['visibleToy']];start=legit[0]['row']['ms'];full=trace
    sampled=[min(legit,key=lambda v:abs(v['row']['ms']-start-dt)) for dt in (448,832,1104,1456,1824,2176,2560,2880,3408)]
    stopped=[v for v in trace if v['row']['act']=='blower-stop' and v['row']['visibleToy']];settled=[v for v in trace if v['row']['act']=='settled' and not v['row']['visibleToy']]
    sampled.extend([stopped[-1],settled[-1]])
    frames=sorted(set(r['frame'] for r in sampled));select='select='+'+'.join('eq(n\\,'+str(i)+')' for i in frames)
    proc=subprocess.Popen(['ffmpeg','-threads','1','-v','error','-i',str(video),'-vf',select,'-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
    images={};w,h=cert['viewport'].values()
    for i in frames:images[i]=Image.frombytes('RGB',(w,h),proc.stdout.read(w*h*3))
    assert proc.wait()==0
    return cert,sampled,images,trace
def main(stock,new,out):
    out.mkdir(parents=True,exist_ok=True);result=[];across=[]
    for c in ('aureus','nexus','atlas','pixel'):
        variants=[native(root/c) for root in (stock,new)];ca,cb=variants[0][0],variants[1][0]
        assert ca['viewport']==cb['viewport'] and ca['stageAtWork']==cb['stageAtWork'] and ca['deviceScaleFactor']==cb['deviceScaleFactor']==1,(c,ca['stageAtWork'],cb['stageAtWork'])
        x,y,w,h=ca['stageAtWork'];gx,gy=variants[0][1][4]['row']['right'];cx,cy=variants[0][1][4]['row']['neck']
        raster=ca['rasterCalibration'];other=cb['rasterCalibration'];fit=json.loads((out/'static-raster-registration.json').read_text())[c]['bestFit'];assert raster['stampWidthVideoPx']==other['stampWidthVideoPx'] and max(abs(a-b) for a,b in zip(raster['stageVideoPx'],other['stageVideoPx']))<=1 and [fit[k] for k in ('dx','dy','scaleDelta')]==[0,0,0],(c,raster,other,fit)
        rx,ry,rw,rh=raster['stageVideoPx'];factor=raster['scaleCSS_to_video']
        def rasterPoint(u,v):return round(rx+(u-x)*factor),round(ry+(v-y)*factor)
        gx,gy=rasterPoint(gx,gy);cx,cy=rasterPoint(cx,cy)
        hand=(gx-75,gy-55,gx+140,gy+50)
        context=(min(cx-90,gx-70),min(cy-141,gy-72),max(cx+115,gx+144),max(cy+45,gy+63))
        tw,th=context[2]-context[0],context[3]-context[1];local=[]
        for page,inds in [('press',range(0,5)),('release',range(5,11))]:
            sh=Image.new('RGB',(tw*2,(th+139)*len(inds)),'#17232a');d=ImageDraw.Draw(sh)
            for col,(cert,samples,imgs,trace) in enumerate(variants):
                for row,k in enumerate(inds):
                    z=samples[k];im=imgs[z['frame']];u,v=col*tw,row*(th+139);nm='stock' if col==0 else 'pump'
                    d.text((u+2,v+1),f"{c} {nm}  PTS {z['pts']:.2f}s  state #{z['sid']}  {z['row']['act']}",fill='white');sh.paste(im.crop(context),(u,v+22));sh.paste(im.crop(hand),(u+5,v+th+28))
                    local.append({'variant':nm,'recordingSHA256':cert['recordingSHA256'],'stageCSS':cert['stageAtWork'],'stageRaster':cert['rasterCalibration']['stageVideoPx'],'handCrop':hand,'contextCrop':context,'frame':z['frame'],'pts':z['pts'],'state':z['sid'],'act':z['row']['act'],'owner':z['row']['owner'],'pressurePlate':z['row']['pressurePlate'],'gripAmount':z['row']['gripAmount'],'index':k})
            sh.save(out/f'{c}-{page}.jpg',quality=92,optimize=True)
        across.append([variants[1][2][variants[1][1][k]['frame']].crop(hand) for k in [1,3,4,6,7,9,10]])
        cues=[]
        for cert,_,_,trace in variants:
            q=cert['cleared']['cues'];played=[r for r in q if r['disposition']=='played'];assert len(q)==len(played)==2 and len({r['id'] for r in played})==2 and cert['sameFacts']
            cues.append({'source':cert['source'],'appAndModule':cert['servedRuntimeSHA256'],'cueNamesAndIDs':[[r['name'],r['id'],r['disposition'],r['visualMs']] for r in q],'recordedFramesWithStamp':len(trace),'actualScreen':cert.get('nativeWindow'),'rasterCalibration':cert['rasterCalibration']})
        result.append({'cast':c,'paired':local,'receipts':cues})
    board=Image.new('RGB',(215*4,130*7),'#17232a');d=ImageDraw.Draw(board)
    for col,pics in enumerate(across):
        for j,pic in enumerate(pics):
            x,y=215*col,130*j;d.text((x+2,y+2),['C-3PO','Sonny','Atlas','Pixel'][col]+'  '+['contact','pressing','compressed','releasing','recoiled','interrupted','after Stop'][j],fill='white');board.paste(pic,(x,y+20))
    board.save(out/'all-four-final-native.jpg',quality=93,optimize=True);(out/'receipt.json').write_text(json.dumps(result,indent=1));print('paired four fixed-scale native trials;16 played cues total')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('stock',type=Path);p.add_argument('new',type=Path);p.add_argument('out',type=Path);a=p.parse_args();main(a.stock,a.new,a.out)
