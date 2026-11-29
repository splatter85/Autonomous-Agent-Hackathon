"""Calibrate actual CSS coordinate scaling of a headed third-monitor video against its painted stamp."""
from pathlib import Path
import json,subprocess,statistics,math
def calibration(case):
    media=case/'workshop.webm';rows=[json.loads(l) for l in (case/'states.ndjson').read_text().splitlines()]
    pts=[float(t.split(',')[0]) for t in subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp_time','-of','csv=p=0',media],text=True).splitlines() if t.split(',')[0].strip()]
    width=256;high=20;raw=subprocess.check_output(['ffmpeg','-threads','1','-v','error','-i',str(media),'-vf',f'crop={width}:{high}:0:0','-pix_fmt','gray','-f','rawvideo','pipe:1']);size=width*high;assert len(raw)==len(pts)*size
    # Highest IDs here have only eight bits. The final eight cells of the bar are opaque black.
    # Measure its terminal pixel repeatedly at different scanlines, independently of decoded payloads.
    edges=[]
    for i in range(len(pts)):
        for y in (2,4,6,8):
            line=raw[i*size+y*width:i*size+(y+1)*width]
            if max(line[110:125])>35:continue
            for j in range(125,192):
                if line[j]>55 and sum(v>55 for v in line[j:j+5])>=4:
                    edges.append(j);break
    assert edges
    end=statistics.mode(edges);scale=end/144
    frames=[]
    for i,pts_ in enumerate(pts):
        sy=round(5*scale);v=[raw[i*size+sy*width+round((8*k+4)*scale)] for k in range(18)]
        if v[0]<215 or v[1]>35 or any(35<q<215 for q in v):continue
        sid=sum(1<<j for j,n in enumerate(v[2:]) if n>=215)
        if sid<len(rows):frames.append([i,pts_,sid])
    assert frames and frames[-1][2]>=len(rows)-2 and len(frames)==frames[-1][0]-frames[0][0]+1 and all(b[2]>=a[2] for a,b in zip(frames,frames[1:])),(case,end,len(frames),frames[:12],frames[-12:])
    # Median painted photo boundary at scene mid-height. Outer UI pixels are uniform light-colored.
    # Fit independent left+right photo edges and compare their expected height to the stamp.
    idx=frames[len(frames)//2][0];buf=subprocess.check_output(['ffmpeg','-v','error','-threads','1','-i',str(media),'-vf','select=eq(n\\,'+str(idx)+')','-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','pipe:1']);vw=1600
    sx,sy,sw,sh=rows[frames[len(frames)//2][2]]['stage'];left=round(sx*scale);right=round((sx+sw)*scale)
    found=[]
    for y in [round((sy+sh*q)*scale) for q in (.27,.38,.46,.56,.65,.73,.82)]:
        line=buf[y*vw*3:(y+1)*vw*3];rgb=lambda x:line[x*3:x*3+3]
        def boundary(ref,xs):
            col=rgb(ref)
            return next((x for x in xs if sum(abs(a-b) for a,b in zip(rgb(x),col))>95),None)
        l=boundary(left-16,range(left-10,left+12));r=boundary(right+16,range(right+10,right-13,-1))
        if l is not None and r is not None:found.append([l,r])
    assert len(found)>=3,(case,found,left,right)
    lp=round(statistics.median(v[0] for v in found));rp=round(statistics.median(v[1] for v in found))+1
    sceneScale=(rp-lp)/sw
    assert abs(sceneScale-scale)<.009,(end,sceneScale,scale,found)
    stage=[lp,round(sy*sceneScale),rp-lp,round(sh*sceneScale)]
    return {'stampWidthVideoPx':end,'stampCSSWidth':144,'stampScale':scale,'stampTerminalCounts':{str(v):edges.count(v) for v in sorted(set(edges))},'photoEdgeSamples':found,'stageCSS':rows[frames[-1][2]]['stage'],'stageVideoPx':stage,'scaleCSS_to_video':sceneScale,'firstMarkedFrame':frames[0][0],'lastMarkedFrame':frames[-1][0],'numMapped':len(frames),'encodedFrames':len(pts),'monotone':True,'notes':'Native video may enlarge a clipped desktop viewport. Marker width and both photo boundaries independently fitted to pixels. Each stored state id and actual encoded PTS validated from the painted bar.','frames':frames}
if __name__=='__main__':
 import sys
 root=Path(sys.argv[1])
 for case in sorted(root.iterdir()):
  if not (case/'workshop.webm').exists():continue
  m=calibration(case);(case/'raster-calibration.json').write_text(json.dumps(m,separators=(',',':')));print(case.name,m['numMapped'],m['stampWidthVideoPx'],m['stageVideoPx'],m['scaleCSS_to_video'],flush=True)
