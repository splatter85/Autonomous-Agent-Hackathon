"""Collate the published frame/phase records and measure idle nib contacts."""
import argparse
import hashlib
import json
import math
import runpy
from pathlib import Path
from collections import Counter
from itertools import groupby

CHECK_RESULT=runpy.run_path(str(Path(__file__).with_name('c20-visual-audit.py')))['result']
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def summarize(root):
    cases=[]
    for dest in sorted((root/'extended-matrix').iterdir()):
        mediafile=dest/'workshop.webm'
        if not mediafile.exists():continue
        cert=read(dest/'receipt.json');src=root/'decoded'/dest.name;info=read(src/'media.json');idx=read(src/'frames.json')
        states=[json.loads(r) for r in (dest/'states.ndjson').read_text(encoding='utf8').splitlines()]
        assert cert['recordingSHA256']==digest(mediafile)==info['sourceSHA256']
        assert cert['telemetrySHA256']==digest(dest/'states.ndjson')
        if len(idx)!=info['chronologicalShots']:raise RuntimeError(dest)
        steps={};maxlinks={};phase_links={};prev=None
        for s in states:
            if s['act']=='work' and s['phase'] not in steps:steps[s['phase']]=s['ms']
            for side,length in s.get('armScale',{}).items():
                phase=s['act']+' / '+s['phase']
                rec=phase_links.setdefault(phase,{}).setdefault(side,{'min':length,'max':length,'maxAdjacentChange':0,'travelAtTransition':0})
                rec['min']=min(rec['min'],length);rec['max']=max(rec['max'],length)
                if prev and side in prev.get('armScale',{}):
                    metric='maxAdjacentChange' if prev['act']+' / '+prev['phase']==phase else 'travelAtTransition'
                    delta=round(abs(length-prev['armScale'][side]),5)
                    if delta>rec[metric]:
                        rec[metric]=delta;rec[metric+'AtStates']=[prev['id'],s['id']];rec[metric+'DtMs']=round(s['ms']-prev['ms'],2)
                if length>maxlinks.get(side,{}).get('value',0):maxlinks[side]={'value':length,'phase':s['phase'],'id':s['id']}
            prev=s
        flaws,witness=CHECK_RESULT(cert['config'],cert['result'])
        if cert['errors'] or cert['hiddenSamples'] or info['invalidOrReversedAfterFirst'] or flaws:raise ValueError((dest,cert['errors'],flaws,cert['hiddenSamples']))
        item=dict(case=dest.name,source=cert['source'],videoSeconds=float(info['media']['format']['duration']),
              decodedVideoFrames=info['decodedFrames'],shots=len(idx),intervalsMs=info['cadenceMs'],badStampFrames=info['invalidOrReversedAfterFirst'],
              phases=list(steps),camera=cert['stageAtWork'],telemetryFrames=len(states),measuredMaxProjectedLinkExtension=maxlinks,armLinkExtensionByPhase=phase_links,
              phasesSheets=[p.name for p in sorted(src.glob('phases-*.jpg'))],workCounts=cert['result']['counts'],unadjudicatedProbe=cert['result']['failures'],reconciledProbe=flaws,thoughtFamilyWitness=witness)
        if cert['config']['outcome']=='local':
            idle=[s for s in states if s['act']=='idle'];touches=[]
            for s in idle:
                if not s.get('idlePen') or 'pen' not in s['props']:continue
                x,y,w,h=s['stage'];m=s['props']['pen'];dist=math.dist((x+775*w/1536,y+607*h/865),m)
                if dist<1.8:touches.append((s['ms'],s['id'],dist))
            groups=[]
            for t in touches:
                if not groups or t[0]-groups[-1][-1][0]>250:groups.append([])
                groups[-1].append(t)
            item.update(idleSupportPhases=sorted(set(s['phase'] for s in idle)),idlePenOwnedSamples=sum(s['idlePen'] for s in idle),
                idleTapWindows=[{'startState':g[0][1],'lastState':g[-1][1],'msFromIdle':round(g[0][0]-idle[0]['ms'],1),'minimumCSSPixelGap':round(min(p[2] for p in g),3)} for g in groups],
                hatOwnership=[k for k,g in groupby((s['hat'] for s in states if s['act']=='hat'))],
                decoratedStop=cert.get('decorativeStop'),settledFactsStable=len({tuple(s['counts']) for s in states if s['act'] not in ('setup','work')})==1)
        cases.append(item)
    report=dict(caseCount=len(cases),totalSeconds=round(sum(r['videoSeconds'] for r in cases),2),
       decodedVideoFrames=sum(r['decodedVideoFrames'] for r in cases),chronologicalScreenshots=sum(r['shots'] for r in cases),
       sourcePins=sorted({r['source'] for r in cases}),cases=cases)
    (root/'native-summary.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print({k:v for k,v in report.items() if k!='cases'})
    for r in cases:
        if 'idleTapWindows' in r:print(r['case'],r['idleTapWindows'],r['hatOwnership'],r['decoratedStop'])
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);v=a.parse_args();summarize(v.root)
