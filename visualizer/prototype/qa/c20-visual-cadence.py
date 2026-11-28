"""Measure real repeated compositor IDs across every 25 fps video frame."""
import argparse
import hashlib
import json
import statistics
import subprocess
from pathlib import Path

def analyze(case):
    rows=[json.loads(s) for s in (case/'states.ndjson').read_text(encoding='utf8').splitlines()]
    video=case/'workshop.webm'
    probe=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp_time','-of','csv=p=0',video],text=True)
    pts=[float(s.split(',')[0]) for s in probe.splitlines() if s.split(',')[0].strip()]
    frames=subprocess.check_output(['ffmpeg','-v','error','-threads','2','-i',video,'-vf','crop=144:12:0:0','-pix_fmt','gray','-f','rawvideo','pipe:1'])
    size=144*12
    assert len(frames)==len(pts)*size
    stamps=[];durations=[];jumps=[];last=None;start=None;temporal=None;valid=0;repeated=0
    for i,t in enumerate(pts):
        a=i*size+5*144
        v=frames[a+4:a+144:8]
        if len(v)!=18 or v[0]<215 or v[1]>35 or any(35<x<215 for x in v):continue
        z=sum(1<<k for k,x in enumerate(v[2:]) if x>=215)
        if z>=len(rows):continue
        stamps.append([i,round(t*1000,3),z])
        if rows[z]['act']=='setup':continue
        valid+=1
        if z==last:repeated+=1;continue
        if last is not None:
            d=round((t-start)*1000)
            durations.append(dict(ms=d,startPTS=start,endPTS=t,act=rows[last]['act'],phase=rows[last]['phase'],stateID=last,nextID=z))
            if z>last+1:jumps.append(z-last-1)
        last=z;start=t
    (case/'video-frame-map.json').write_text(json.dumps({'videoSHA256':hashlib.file_digest(video.open('rb'),'sha256').hexdigest(),'columns':['videoFrame','actualVideoPTS_ms','paintedStateID'],'frames':stamps,'unmappedVideoFrames':len(pts)-len(stamps)},separators=(',',':')),encoding='utf8')
    expected=40
    if start is not None:durations.append(dict(ms=round((pts[-1]+.04-start)*1000),startPTS=start,endPTS=pts[-1]+.04,act=rows[last]['act'],phase=rows[last]['phase'],stateID=last,nextID=None))
    gaps=[round(b['ms']-a['ms'],2) for a,b in zip(rows,rows[1:]) if b['act']!='setup']
    observed=[r for r in durations if r['phase']!='At rest' and r['act'] not in ('settled','hat-stop-after')]
    freezes=[r for r in observed if r['ms']>=120]
    return dict(case=case.name,position='per-video; server timing and encoder/compositor duplication are distinct',validVideoFrames=valid,repeatedStampFrames=repeated,
       expectedVideoFrameMs=expected,distinctStampRuns=len(durations),longestInActivePhases=sorted(observed,key=lambda r:r['ms'],reverse=True)[:5],
       activeRuns120msOrLonger=len(freezes),activeRuns200msOrLonger=sum(x['ms']>=200 for x in freezes),allMaxSampledTelemetryGapMs=max(gaps,default=None),medianSampledTelemetryGapMs=statistics.median(gaps) if gaps else None,
       markerSkippedCount=sum(jumps),maxSkippedOnOneVideoChange=max(jumps,default=0))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('out',type=Path);p.add_argument('--reuse',type=Path);a=p.parse_args()
    old={r['case']:r for r in json.loads(a.reuse.read_text(encoding='utf8'))} if a.reuse else {}
    data=[]
    for c in sorted(a.source.iterdir()):
        if not (c/'states.ndjson').is_file() or not (c/'workshop.webm').is_file():continue
        m=c/'video-frame-map.json';receipt=json.loads((c/'receipt.json').read_text(encoding='utf8'))
        if c.name in old and m.is_file() and json.loads(m.read_text(encoding='utf8')).get('videoSHA256')==receipt['recordingSHA256']:
            data.append(old[c.name])
        else:data.append(analyze(c))
    a.out.write_text(json.dumps(data,indent=2),encoding='utf8')
    print([(x['case'],x['activeRuns200msOrLonger'],x['longestInActivePhases'][0]['ms']) for x in data],flush=True)
