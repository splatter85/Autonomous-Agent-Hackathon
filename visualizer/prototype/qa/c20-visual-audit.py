"""Independently reconcile the original AV15 and the C18-room case records."""
import argparse
import collections
import copy
import hashlib
import itertools
import json
from pathlib import Path

CAST=('aureus','nexus','atlas','pixel')
OUT=('dispatch','local','review','split')
EXPECTED=dict(dispatch=[1,1,1,1,0],local=[1,1,0,0,0],review=[1,0,0,0,1],split=[1,1,1,1,1])
def read(p):return json.loads(p.read_text(encoding="utf8"))
def filehash(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def witness(trace):
    for index,req in enumerate(trace):
        if req.get('name')!='thought' or req.get('disposition')!='coalesced':continue
        for earlier in reversed(trace[:index]):
            if earlier.get('epoch')!=req.get('epoch') or earlier.get('name') not in ('thought','hum') or earlier.get('disposition')!='played':continue
            # Both visualMs stamps are sampled on the same real performance clock.
            gap=req['visualMs']-earlier['visualMs']
            if 0<=gap<6000 and 'scheduledMs' in earlier:
                return dict(request=req['id'],priorPlayed=earlier['id'],priorName=earlier['name'],epoch=req['epoch'],priorVisualMs=earlier['visualMs'],requestVisualMs=req['visualMs'],gapMs=gap)
    return None
def result(cfg,r):
    flaws=list(r['failures']);trace=r['cues'];w=witness(trace)
    if w and 'Missing scheduled thought' in flaws:flaws.remove('Missing scheduled thought')
    if not cfg['reduced'] and cfg['outcome']!='review':
        if not any(e.get('name')=='thought' and e.get('disposition')=='played' for e in trace) and not w:
            flaws.append('No played thought and no admissible quiet-family witness')
    if r.get('counts')!=EXPECTED[cfg['outcome']]:flaws.append('Incorrect final counts')
    if r.get('frames',0)<1 or r.get('maxRenderedGripErrorPx',1)>.35:flaws.append('Missing or excessive rendered grip')
    if r.get('maxGripErrorPx',1)>1e-5:flaws.append('Model grip error')
    if any(abs(s['deltaMs'])>80 for s in r['sync']):flaws.append('Timing exceeds 80 ms')
    return list(dict.fromkeys(flaws)),w
def audit(root,classic_only=False,classic='classic-matrix',extended='extended-matrix',output=None,replays=()):
    mdir=root/classic;m=read(mdir/'run-manifest.json')
    files=sorted((mdir/'cases').glob('*.json'));receipts=[]
    for p in files:
        r=read(p);assert filehash(p)==m['cases'][p.name] and r['run']==m['run'],p
        receipts.append(('classic',r,r,p))
    replacements={}
    performed=[]
    for path in replays:
        replay=root/path
        assert replay.resolve().is_relative_to(root.resolve()),replay
        config=read(replay)['config']
        key=(config['robot'],config['room'],config['outcome'],config['reduced'])
        assert key not in replacements,key
        replacements[key]=replay
    if not classic_only:
        for original in sorted((root/extended).glob('*/receipt.json')):
            p=original
            doc=read(p)
            config=doc['config']
            key=(config['robot'],config['room'],config['outcome'],config['reduced'])
            if key in replacements:
                p=replacements.pop(key)
                before_failures=doc.get('result',{}).get('failures',[])
                assert doc['errors'] or before_failures,'Refusing to replace an already successful matrix case'
                current=read(p)
                assert current['config']==config,p
                assert doc['source']==current['source']==m['run']['sourceCommit'],p
                performed.append({
                    'case':list(key),
                    'original':original.relative_to(root).as_posix(),
                    'originalSHA256':filehash(original),
                    'originalErrors':doc['errors'],
                    'originalFailures':before_failures,
                    'replay':p.relative_to(root).as_posix(),
                    'replaySHA256':filehash(p),
                })
                doc=current
            receipts.append(('extended',config,doc.get('result'),p))
    assert not replacements,'Replay without preserved original '+str(replacements)
    report=dict(families={},qualified=0,issues=[],negativeControls={},rows=[],adjudicatedReplays=performed,rawLegacyManifestSHA256=filehash(mdir/'run-manifest.json'),classicRun=m['run'])
    seen=set();positions=collections.defaultdict(set);timing=[]
    for family,cfg,r,p in receipts:
        ident=(cfg['room'],cfg['robot'],cfg['outcome'],cfg['reduced'])
        if ident in seen:report['issues'].append(['duplicate',ident])
        seen.add(ident)
        if not r:report['issues'].append([str(p),'missing case result']);continue
        flaws,w=result(cfg,r)
        if family=='extended':
            d=read(p);flaws.extend(d['errors'])
            if d.get('source')!=m['run']['sourceCommit']:flaws.append('Candidate source mismatch')
            vis=d.get('visibilityHistory')
            if not classic_only and (not vis or any(v.get('state')!='visible' for v in vis)):flaws.append('Missing/nonvisible extended matrix visibility trace')
            positions[cfg['room']].add((cfg['desk'],cfg['tube']))
            if cfg['record']:
                if d.get('hiddenSamples')!=0:flaws.append('hidden capture')
                if not d.get('recordingSHA256'):flaws.append('missing recording')
                if cfg['outcome']=='local':
                    s=d.get('decorativeStop',{})
                    if s.get('beforeOwner')!='right' or s.get('afterProp')!=False or s.get('afterNative')!=False or not s.get('sameFacts'):flaws.append('decorative Stop coverage')
        if w and 'Missing scheduled thought' in r['failures'] and not report['negativeControls']:
            for name,change in (('removePlayed',lambda t:[x for x in t if x.get('id')!=w['priorPlayed']]),('removeRequest',lambda t:[x for x in t if x.get('id')!=w['request']]),('wrongEpoch',lambda t:[dict(x,epoch=-1) if x.get('id')==w['priorPlayed'] else x for x in t]),('outside6000ms',lambda t:[dict(x,visualMs=w['requestVisualMs']-6001) if x.get('id')==w['priorPlayed'] else x for x in t])):
                modified=dict(r,cues=change(r['cues']));f,_=result(cfg,modified)
                report['negativeControls'][name]=bool(f)
                if not f:report['issues'].append(['negative control escaped',name])
        if flaws:report['issues'].append([ident,flaws])
        else:report['qualified']+=1
        timing.extend(abs(s['deltaMs']) for s in r['sync'])
        report['rows'].append(dict(identity=ident,family=family,source=str(p.relative_to(root)).replace('\\','/'),
          rawFailures=r['failures'],thoughtFamilyWitness=w,failures=flaws,frames=r['frames'],maxRenderedGripPx=r['maxRenderedGripErrorPx'],timedPairs=len(r['sync'])))
    for family,rooms in [('classic',('bright','study'))]+([] if classic_only else [('extended',('observatory','conservatory'))]):
        expected=set(itertools.product(rooms,CAST,OUT,(False,True)));missing=sorted(expected-seen)
        if missing:report['issues'].append(['missing',missing])
        report['families'][family]=len(expected&seen)
    if not classic_only and any(len(positions[room])!=9 for room in ('observatory','conservatory')):report['issues'].append(['missing finish pairs'])
    report['finishPairs']={k:sorted(v) for k,v in positions.items()}
    report['timedPairs']=len(timing);report['maxAbsAudioVisualMs']=max(timing,default=None)
    report['maxRenderedGripCSSPx']=max((row['maxRenderedGripPx'] for row in report['rows']),default=None)
    path=root/(output or ('classic-audit.json' if classic_only else 'matrix-audit.json'))
    path.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print(report['families'],report['qualified'],'qualified;',len(report['issues']),'issues;',len(timing),'pairs;',report['maxAbsAudioVisualMs'],'ms;',report['negativeControls'])
    if report['issues']:raise SystemExit(1)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);a.add_argument('--classic-only',action='store_true');a.add_argument('--classic',default='classic-matrix');a.add_argument('--extended',default='extended-matrix');a.add_argument('--report');a.add_argument('--replay',type=Path,action='append',default=[]);p=a.parse_args();audit(p.root,p.classic_only,p.classic,p.extended,p.report,p.replay)
