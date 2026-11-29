// Windows Chromium qualification. The base server reads the immutable pickup's Git blobs.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {mkdir, readFile, readdir, writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {setup} from './polish-a-review-browser.mjs';
import {advance, begin, check, click, configure, select, sha} from './polish-d1-browser.mjs';

const pickup = '209e63fbbed8e6f86a84b002697a8c5020e38887';
const [mode, destination, candidatePin] = process.argv.slice(2);
if(candidatePin)assert.match(candidatePin,/^[a-f0-9]{40}$/);
assert.ok(['baseline', 'performance', 'matrix', 'lifecycle', 'native','standalone'].includes(mode) && destination,
  'Usage: node qa/polish-e-qualification.mjs baseline|performance|matrix|lifecycle|native|standalone NEW_OUTPUT [CANDIDATE_PIN]');
const out = path.resolve(destination);
await mkdir(out, {recursive:true});
assert.deepEqual(await readdir(out), [], 'Use a fresh evidence directory');
const repo = fileURLToPath(new URL('../../../', import.meta.url));
const git = (...args) => execFileSync('git', args, {cwd:repo, maxBuffer:32*1024*1024});
const viewport = {width:1440, height:900};
const receipt = {mode, pickup, worktreeHead:git('rev-parse','HEAD').toString().trim(), host:os.hostname(),
  os:os.release(), viewport, seed:.69, driverSha256:sha(await readFile(fileURLToPath(import.meta.url))),
  samples:[], captures:[], completed:false};
const save = () => writeFile(path.join(out,'receipt.json'), JSON.stringify(receipt,null,2)+'\n');
const h = await setup({baseline:pickup});
const pageOptions = {viewport, controlled:false, seed:receipt.seed};

async function shot(page, name) {
  const bytes = await page.locator('#workstation').screenshot({path:path.join(out,name),type:'jpeg',quality:92});
  receipt.captures.push({name, sha256:sha(bytes)});
}

async function metrics(cdp) {
  const allowed = ['TaskDuration','ScriptDuration','LayoutCount','RecalcStyleCount','JSHeapUsedSize','Nodes'];
  return Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics
    .filter(metric=>allowed.includes(metric.name)).map(metric=>[metric.name,metric.value]));
}

function summarize(rows) {
  const gaps=rows.flatMap(row=>row.gapsMs).sort((a,b)=>a-b);
  const duration=gaps.reduce((a,b)=>a+b,0);
  const cost=(name)=>1000*rows.reduce((sum,row)=>sum+row.after[name]-row.before[name],0)/gaps.length;
  const rank=q=>gaps[Math.ceil(gaps.length*q)-1];
  return {windows:rows.length, intervals:gaps.length, elapsedMs:duration,
    fps:gaps.length*1000/duration,p50Ms:rank(.5),p95Ms:rank(.95),p99Ms:rank(.99),maxMs:gaps.at(-1),
    over25Ms:gaps.filter(gap=>gap>25).length, taskMsPerInterval:cost('TaskDuration'),
    scriptMsPerInterval:cost('ScriptDuration'),
    heapDeltaBytesByWindow:rows.map(row=>row.after.JSHeapUsedSize-row.before.JSHeapUsedSize),
    nodeDeltaByWindow:rows.map(row=>row.after.Nodes-row.before.Nodes),
    layoutCountByWindow:rows.map(row=>row.after.LayoutCount-row.before.LayoutCount)};
}

async function measure(version, workload) {
  const {context,page}=await h.pageFor(version,pageOptions);
  try {
    await configure(page,'pixel');
    if(workload==='saved-ledger'){
      await click(page,'load-example');
      await page.waitForFunction(()=>pixelPreview.getObservation()?.scope.source==='authored-example'
        && document.querySelector('#work-list .work-item summary'),null,{polling:50});
    }
    if(mode==='baseline' && workload==='work')await shot(page,'pickup-wide-pixel.jpg');
    const cdp=await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    const before=await metrics(cdp);
    if(workload==='work')await begin(page,'work');
    if(workload==='desk-drop'){
      await select(page,'receiving-route','desk-drop');await select(page,'courier-variant','reginald:funny-b');
      await click(page,'preview-receiving');
    }
    const sample=await page.evaluate(workload=>new Promise(resolve=>{
      const times=[], phases=new Set(), rows=[];
      const summary=document.querySelector('#work-list .work-item summary');
      function frame(t){
        times.push(t);
        phases.add(workload==='desk-drop'?(pixelPreview.getReceiving().active?.phase??'settled'):pixelPreview.getMotion().phase);
        const elapsed=t-times[0];
        if(workload==='saved-ledger' && rows.length<8 && elapsed>=500*(rows.length+1)){
          summary.click();rows.push(summary.parentElement.open);
        }
        if(elapsed<(workload==='desk-drop'?9000:6000))requestAnimationFrame(frame);
        else resolve({times,phases:[...phases],rows});
      }
      requestAnimationFrame(frame);
    }),workload);
    const after=await metrics(cdp);
    const gapsMs=sample.times.slice(1).map((t,i)=>t-sample.times[i]);
    assert.ok(gapsMs.length>30);
    if(workload==='work'||workload==='desk-drop')assert.ok(sample.phases.length>=2);
    if(workload==='saved-ledger')assert.equal(sample.rows.length,8);
    const row={version,workload,gapsMs,before,after,phases:sample.phases,rows:sample.rows};
    receipt.samples.push(row);await save();
    console.log(version, workload, JSON.stringify(summarize([row])));
  } finally {await context.close();}
}

const machines=['retro','industrial','smart'], pipes=['classic','industrial','transit'];
const casts=['pixel','nexus','atlas','aureus'];
const variants=['normal','funny-a','funny-b'], couriers=['bolt','reginald','tank','zip'];
const readReceiving=page=>page.evaluate(()=>pixelPreview.getReceiving());
const getFacts=page=>page.evaluate(()=>({work:pixelPreview.getState(),source:pixelPreview.getObservation()}));

async function setStyles(page,machine,inbound,outlet){
  for(const [id,value] of [['intake-style',machine],['inbound-style',inbound],['outlet-style',outlet]])
    await select(page,id,value);
  await advance(page,64);
  const selected=await readReceiving(page);
  assert.deepEqual(selected.styles,{machine,inbound,outlet});
  for(const query of ['[data-machine-shell="'+machine+'"]','[data-pipe-shell="inbound"][data-pipe-style="'+inbound+'"]',
    '[data-pipe-shell="outlet"][data-pipe-style="'+outlet+'"]']){
    assert.equal(await page.locator(query).count(),1,'painted skin '+query);
  }
}

async function targetRects(page){
  await page.locator('#workstation').scrollIntoViewIfNeeded();
  return page.evaluate(()=>Array.from(document.querySelectorAll('[data-status-target]')).map(el=>{
    const r=el.getBoundingClientRect(), x=r.x+r.width/2,y=r.y+r.height/2;
    return {id:el.dataset.statusTarget,width:r.width,height:r.height,enabled:!el.disabled,
      label:el.getAttribute('aria-label')||el.textContent.trim(),operable:document.elementFromPoint(x,y)?.closest('button')===el};
  }));
}
async function lab(page,courier,variant,route='desk-drop'){
  await select(page,'receiving-route',route);
  await select(page,'courier-variant',courier+':'+variant);
  await click(page,'preview-receiving');
  await advance(page,32);
}
async function stepTo(page,progress){
  for(let i=0;i<190;i++){
    const a=(await readReceiving(page)).active;
    assert.ok(a,'delivery ended before progress '+progress);
    if(a.progress>=progress)return a;
    await advance(page,64);
  }
  throw Error('Delivery did not reach progress '+progress);
}

async function crop(page,name){
  const clip=await page.locator('#workstation').evaluate(svg=>{
    const matrix=svg.getScreenCTM(),a=new DOMPoint(0,317).matrixTransform(matrix),b=new DOMPoint(365,575).matrixTransform(matrix);
    return {x:Math.floor(a.x+scrollX),y:Math.floor(a.y+scrollY),width:Math.floor(b.x-a.x),height:Math.floor(b.y-a.y)};
  });
  const bytes=await page.screenshot({type:'jpeg',quality:94,clip,path:path.join(out,name)});
  receipt.captures.push({name,sha256:sha(bytes)});
}
const landmarks={
  bolt:{'funny-a':[.39,.54],'funny-b':[.653,.684,.706]},
  reginald:{'funny-a':[.345,.39,.435],'funny-b':[.32,.365,.415,.47]},
  tank:{'funny-a':[.32,.356,.433],'funny-b':[.32,.45]},
  zip:{'funny-a':[.185,.247],'funny-b':[.299,.37,.445]}
};
function matrixSheets(){
  execFileSync('python',['-c',String.raw`
from pathlib import Path
from PIL import Image,ImageDraw
import json,sys
p=Path(sys.argv[1])
r=json.loads((p/'receipt.json').read_text(encoding='utf-8'))
def board(name,rows,cell):
    width,height=cell
    tiles=Image.new('RGB',(width*max(len(row) for row in rows),(height+22)*len(rows)),(30,33,33))
    pen=ImageDraw.Draw(tiles)
    for y,row in enumerate(rows):
        for x,(label,file) in enumerate(row):
            with Image.open(p/file) as native:
                native.thumbnail((width,height),Image.Resampling.LANCZOS)
                tiles.paste(native,(x*width,y*(height+22)+22))
            pen.text((x*width+4,y*(height+22)+3),label,fill='white')
    tiles.save(p/name,quality=93)
for m in ('retro','industrial','smart'):
    rows=[[((e['i']+' / '+e['o']),e['name']) for e in r['equipment'] if e['m']==m and e['i']==i]
          for i in ('classic','industrial','transit')]
    board(m+'-equipment-sheet.jpg',rows,(354,200))
board('email-stages.jpg',[[(row['machine']+' / '+str(f['requested'])+' / '+f['phase'],f['name'])
      for f in row['frames']] for row in r['email']],(245,138))
for courier in ('bolt','reginald','tank','zip'):
    rows=[]
    for v in ('normal','funny-a','funny-b'):
        row=next(a for a in r['choreographies'] if a['courier']==courier and a['variant']==v)
        frames=row['frames']
        rows.append([(v+' '+f['phase']+' '+str(round(100*f['progress']))+'%',f['name']) for f in frames])
    board(courier+'-choreography-sheet.jpg',rows,(177,125))
board('all-casts-contact.jpg',[[(a['courier']+' / '+a['variant'],a['courier']+'-'+a['variant']+'-full.jpg')
      for a in r['choreographies'] if a['courier']==c] for c in ('bolt','reginald','tank','zip')],(350,197))
`,out]);
}

async function matrix(){
  const {page,context}=await h.pageFor('current',{...pageOptions,controlled:true});
  try {
    if(await page.locator('#auto-cinematics').getAttribute('aria-pressed')==='true')await click(page,'auto-cinematics');
    receipt.equipment=[];receipt.choreographies=[];
    for(const [mi,m] of machines.entries()){
      await configure(page,casts[mi]);
      for(const i of pipes)for(const o of pipes){
        await setStyles(page,m,i,o);
        const name='equipment-'+m+'-'+i+'-'+o+'.jpg';
        await shot(page,name);
        const targets=await targetRects(page);
        assert.equal(targets.length,6);
        assert.ok(targets.every(t=>t.enabled&&t.operable&&t.label),JSON.stringify(targets));
        receipt.equipment.push({m,i,o,name,targets});
      }
    }
    receipt.email=[];
    for(const [index,machine] of machines.entries()){
      const pipe=pipes[index];
      await setStyles(page,machine,pipe,pipe);
      const facts=await getFacts(page);
      await lab(page,'bolt','normal','email');
      const frames=[];
      for(const point of [.18,.39,.55,.655,.70,.83,.94]){
        const a=await stepTo(page,point);
        assert.equal(a.route,'email');
        assert.equal(await page.locator('[data-courier-actor]').count(),0);
        const name='email-'+machine+'-'+Math.round(point*100)+'.jpg';
        await shot(page,name);frames.push({name,requested:point,phase:a.phase,progress:a.progress});
      }
      await advance(page,6000);
      assert.equal((await readReceiving(page)).active,null);
      assert.deepEqual(await getFacts(page),facts);
      receipt.email.push({machine,pipe,frames});
    }
    for(const [i,courier] of couriers.entries()){
      if(casts[i]==='pixel'){
        await page.locator('[data-character="pixel"]').evaluate(el=>el.click());
        await page.locator('.room-picker [data-room="bright"]').evaluate(el=>el.click());
        await page.waitForFunction(()=>pixelPreview.getMotion().character==='pixel'&&pixelPreview.getMotion().room==='bright'
          &&!pixelPreview.getIdle().appearanceLoading,null,{polling:40});
      }
      await configure(page,casts[i]);
      await setStyles(page,machines[i%3],pipes[i%3],pipes[(i+1)%3]);
      for(const variant of variants){
        const before=await getFacts(page);
        await lab(page,courier,variant);
        const points=[...new Set([.17,.32,.55,.60,.65,.86,...(landmarks[courier][variant]??[])])].sort((a,b)=>a-b);
        const row={courier,variant,cast:casts[i],frames:[]};
        for(const point of points){
          const a=await stepTo(page,point);
          assert.equal(a.courier,courier);assert.equal(a.variant,variant);
          const name=courier+'-'+variant+'-'+String(Math.round(point*1000)).padStart(3,'0')+'.jpg';
          await crop(page,name);
          const f=a.frame;
          row.frames.push({name,requested:point,progress:a.progress,phase:f.phase,beat:f.beat,paper:f.paper,feet:f.feet,hands:f.hands});
          if(point===.60){
            assert.ok(f.contact&&f.paper.owner==='courier');
            assert.equal(f.paper.tip.x,167);assert.equal(f.paper.tip.y,495);
            assert.equal(await page.locator('[data-courier-paper]').count(),1);
            await shot(page,courier+'-'+variant+'-full.jpg');
          }
        }
        await advance(page,4000);assert.equal((await readReceiving(page)).active,null);
        assert.equal(await page.locator('[data-courier-actor]').count(),0);
        assert.deepEqual(await getFacts(page),before,'lab preview changed facts');
        receipt.choreographies.push(row);await save();
      }
    }
    await setStyles(page,'smart','industrial','transit');
    await page.reload({waitUntil:'networkidle'});
    await page.waitForFunction(()=>!!window.pixelPreview?.getReceiving,null,{polling:50});
    assert.deepEqual((await readReceiving(page)).styles,{machine:'smart',inbound:'industrial',outlet:'transit'});
  } finally {await context.close();}
}

async function sourceLifecycle(page){
  const identity={source:'e-fixture',run:'isolated-e',worker:'worker',queue:'receiving'};
  const base={received:['000028'],completed:[],reviews:[],dispatched:[],delivered:[],
    workerQueue:{queueId:'receiving',pending:[]},director:false,continuity:false};
  const cut=(seq,facts)=>({kind:'snapshot',seq,facts});
  const event=(seq,item,source)=>({kind:'event',seq,type:'received',item,...(source?{
    capture:{source,receivedAt:'2026-11-29T11:11:17.748347+00:00'}}:{})});
  const producer='isolated-qualification-fixture';
  let packets=[cut(0,base)], malformed=false, requests=0;
  await page.route('**/observation-source.json',r=>r.fulfill({json:{enabled:true,version:2,provenance:'fixture',
    producer,endpoint:'/package-e-only.json',scope:identity}}));
  await page.route('**/package-e-only.json',r=>{
    requests++;
    if(malformed)return r.fulfill({json:{invalidFixture:true}});
    const now=Date.now()-10;
    return r.fulfill({json:{profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',
      producer,version:2,scope:identity,recheckpoint:false,generatedAt:new Date(now).toISOString(),
      expiresAt:new Date(now+30000).toISOString(),packets}});
  });
  await page.reload({waitUntil:'networkidle'});
  const cursor=seq=>page.waitForFunction(n=>pixelPreview.getObservation()?.cursor===n,seq,{polling:60,timeout:12000});
  const update=async p=>{packets=[p];await cursor(p.seq);await advance(page,48);};
  await cursor(0);
  assert.equal((await readReceiving(page)).active,null);
  assert.equal(await page.locator('#preview-receiving').isDisabled(),true);
  await update(event(1,'000029','mailpit'));
  const mail=(await readReceiving(page)).active;assert.equal(mail.route,'email');
  const state=await page.evaluate(()=>pixelPreview.getObservation());
  assert.deepEqual([state.received,state.completed,state.reviewCount,state.director,state.continuity,state.activity],
    [2,0,0,false,false,null]);
  await advance(page,12000);
  await update(event(2,'000029','mailpit'));
  assert.equal((await readReceiving(page)).active,null);
  await update(event(3,'unrouted'));
  assert.equal(await page.locator('[data-courier-actor]').count(),0);
  assert.ok(!['email','desk-drop'].includes((await readReceiving(page)).active?.route));
  await advance(page,12000);
  await update(event(4,'drop','desk-drop'));
  const carried=(await readReceiving(page)).active;assert.equal(carried.route,'desk-drop');
  await update(event(5,'mail-behind-drop','mailpit'));
  await update(event(6,'drop','mailpit'));
  const overlap=await readReceiving(page), sourceWhileQueued=await page.evaluate(()=>pixelPreview.getObservation());
  assert.equal(overlap.active.id,carried.id);
  assert.deepEqual(overlap.queue.pending.map(r=>[r.item,r.route]),[['mail-behind-drop','email']]);
  assert.equal(sourceWhileQueued.received,5);assert.equal(sourceWhileQueued.activity,null);
  malformed=true;
  await page.waitForFunction(()=>/last known/i.test(document.querySelector('#source-mode').textContent),null,{polling:80,timeout:12000});
  assert.equal((await readReceiving(page)).active,null);
  assert.equal(await page.locator('[data-courier-actor]').count(),0);
  assert.deepEqual((await readReceiving(page)).queue.pending,[]);
  const recovered=cut(7,{...base,received:['000028','000029','unrouted','drop','mail-behind-drop','hist']});
  packets=[recovered];malformed=false;
  await cursor(7);await advance(page,128);
  assert.equal((await readReceiving(page)).active,null);
  const final=await page.evaluate(()=>pixelPreview.getObservation());
  assert.equal(final.received,6);assert.equal(final.activity,null);
  receipt.fixture={requests,initial:base,mail,overlap:{active:overlap.active.id,pending:overlap.queue.pending,
    received:sourceWhileQueued.received},final,disconnectedWhileCarrying:true};
}
async function lifecycle(){
  const {page,context}=await h.pageFor('current',{...pageOptions,controlled:true});
  try{
    await configure(page,'pixel');
    receipt.lifecycle=[];
    await check(page,'office-life',true);await advance(page,64);
    const face=()=>page.evaluate(()=>{const p=pixelPreview.getSensory().renderedPose;return [p.view,p.gazeX,p.tilt];});
    const atRest=await face();
    await lab(page,'bolt','normal','unknown');
    const neutral=await stepTo(page,.40);
    assert.equal(neutral.frame.visible,false);assert.equal(neutral.courier,null);assert.equal(neutral.variant,null);
    const duringNeutral=await face();
    assert.deepEqual(duringNeutral,atRest,'neutral receipt generated a directional reaction');
    receipt.neutral={before:atRest,during:duringNeutral,route:neutral.route,courier:neutral.courier,
      variant:neutral.variant,visible:neutral.frame.visible,progress:neutral.progress};
    await shot(page,'neutral-idle-worker.jpg');
    await advance(page,1000);await check(page,'office-life',false);
    for(const action of ['stop','reset','import','hidden','room']){
      await click(page,'reset-preview');await advance(page,128);
      await lab(page,'tank','funny-b');await stepTo(page,.35);
      if(action==='stop')await click(page,'stop-cycle');
      if(action==='reset')await click(page,'reset-preview');
      if(action==='room'){
        await page.locator('.room-picker [data-room="study"]').evaluate(e=>e.click());
        await page.waitForFunction(()=>pixelPreview.getMotion().room==='study',null,{polling:40});
      }
      if(action==='import'){await click(page,'load-example');await page.waitForFunction(()=>!!pixelPreview.getObservation(),null,{polling:60});}
      if(action==='hidden'){
        await page.evaluate(()=>{
          Object.defineProperty(document,'hidden',{configurable:true,value:true});
          document.dispatchEvent(new Event('visibilitychange'));
          delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));
        });
      }
      await advance(page,128);
      assert.equal((await readReceiving(page)).active,null,action+' did not clear arrival');
      assert.equal(await page.locator('[data-courier-actor]').count(),0);
      assert.equal(await page.locator('[data-courier-paper]').count(),0);
      receipt.lifecycle.push({action,remaining:await readReceiving(page)});
    }
    await click(page,'reset-preview');await advance(page,128);
    await lab(page,'zip','funny-a');await stepTo(page,.60);
    const contact=await readReceiving(page);
    await setStyles(page,'industrial','transit','classic');
    const changed=await readReceiving(page);
    assert.equal(contact.active.id,changed.active.id);
    assert.equal(changed.active.frame.paper.owner,'courier');
    assert.ok(Math.hypot(changed.active.frame.paper.tip.x-167,changed.active.frame.paper.tip.y-495)<.01);
    await shot(page,'style-change-contact.jpg');
    await advance(page,9000);
    await check(page,'reduced-motion',true);
    await lab(page,'bolt','funny-a');
    const reduced=await readReceiving(page);
    if(reduced.active?.frame){assert.equal(reduced.active.frame.variant,'normal');}
    await advance(page,10000);assert.equal((await readReceiving(page)).active,null);
    await lab(page,'tank','funny-b','email');
    const quietEmail=await stepTo(page,.40);
    assert.equal(quietEmail.frame.routeProgress,1);assert.equal(quietEmail.frame.gripperVisible,false);
    assert.equal(quietEmail.frame.paper.tip.x,167);assert.equal(quietEmail.frame.paper.tip.y,495);
    await shot(page,'reduced-email-at-feeder.jpg');
    await advance(page,3200);
    await check(page,'reduced-motion',false);
    await select(page,'sample-arrival','desk-drop');await select(page,'outcome','split');await click(page,'play-cycle');
    for(let i=0;i<110;i++){await advance(page,1000);if(!await page.evaluate(()=>pixelPreview.getMotion().busy))break;}
    const split=(await getFacts(page)).work;assert.equal(split.received.length,1);assert.equal(split.reviews.length,1);
    assert.equal(split.completed.length,1);
    receipt.split=split;
    await click(page,'reset-preview');await advance(page,128);
    await select(page,'sample-arrival','desk-drop');await select(page,'outcome','local');await check(page,'long-work',true);
    await click(page,'play-cycle');
    for(let i=0;i<50&&await page.locator('#demo-intake').isDisabled();i++)await advance(page,640);
    assert.equal(await page.locator('#demo-intake').isDisabled(),false);
    const working=(await getFacts(page)).work;
    await click(page,'demo-intake');await advance(page,128);
    assert.equal((await readReceiving(page)).active.route,'desk-drop');
    assert.equal((await readReceiving(page)).active.variant,'normal','busy drop should suppress comedy');
    await advance(page,9600);
    const overlap=(await getFacts(page)).work;
    assert.equal(overlap.activeItem,working.activeItem);
    assert.equal(overlap.received.length,2);assert.equal(overlap.queued.length,1);
    assert.equal(overlap.completed.length,0);
    receipt.busy={before:working,after:overlap};
    await click(page,'reset-preview');await advance(page,128);
    for(const size of [viewport,{width:390,height:844}]){
      await page.setViewportSize(size);await advance(page,128);
      for(const cinema of [false,true]){
        if((await page.locator('#cinema-toggle').getAttribute('aria-pressed')==='true')!==cinema)await click(page,'cinema-toggle');
        await advance(page,128);await page.waitForTimeout(60);
        const targets=await targetRects(page);
        assert.equal(targets.length,6);
        assert.ok(targets.every(t=>t.enabled&&t.operable&&t.label),JSON.stringify({size,cinema,targets}));
        await shot(page,'hitboxes-'+size.width+'-'+cinema+'.jpg');
        receipt.lifecycle.push({size,cinema,targets});
      }
    }
    await sourceLifecycle(page);
  }finally{await context.close();}
}

async function nativeMotion(){
  receipt.films=[];
  const cases=[['bolt','funny-b','pixel'],['reginald','funny-b','nexus'],['tank','funny-a','atlas'],['zip','funny-b','aureus']];
  for(const [courier,variant,cast] of cases){
    const {page,context}=await h.pageFor('current',{...pageOptions,recordVideo:{dir:out,size:viewport}});
    const video=page.video();
    let data;
    try{
      await configure(page,cast);
      if(await page.locator('#auto-cinematics').getAttribute('aria-pressed')==='true')await click(page,'auto-cinematics');
      await select(page,'intake-style',machines[cases.findIndex(a=>a[0]===courier)%3]);
      await select(page,'receiving-route','desk-drop');
      await select(page,'courier-variant',courier+':'+variant);
      await page.locator('#workstation').scrollIntoViewIfNeeded();
      const bounds=await page.locator('#workstation').evaluate(svg=>{
        const m=svg.getScreenCTM(),a=new DOMPoint(0,317).matrixTransform(m),b=new DOMPoint(410,580).matrixTransform(m);
        return {x:Math.floor(a.x),y:Math.floor(a.y),w:Math.floor(b.x-a.x),h:Math.floor(b.y-a.y)};
      });
      const frames=await page.evaluate(()=>new Promise((resolve,reject)=>{
        const states=[];let started=false;
        const initial=performance.now();
        document.querySelector('#preview-receiving').click();
        function frame(t){
          const a=pixelPreview.getReceiving().active;
          if(a){started=true;const f=a.frame;
            if(f)states.push({t,progress:a.progress,phase:f.phase,beat:f.beat,owner:f.paper.owner,x:f.body.hip.x,
              feet:f.feet.map(({x,y,planted})=>({x,y,planted})),paper:f.paper.tip});
          }
          if(!a&&started)return resolve(states);
          if(t-initial>16000)return reject(Error('Native delivery timed out'));
          requestAnimationFrame(frame);
        }
        requestAnimationFrame(frame);
      }));
      assert.ok(frames.some(f=>f.phase==='contact')&&frames.some(f=>f.phase==='exit'));
      assert.deepEqual([...new Set(frames.map(f=>f.owner))],['courier','rollers','intake']);
      data={courier,variant,cast,bounds,frames};
    }finally{await context.close();}
    const name=courier+'-'+variant+'.webm', file=path.join(out,name);
    const {rename}=await import('node:fs/promises');
    await rename(await video.path(),file);
    const stream=JSON.parse(execFileSync('ffprobe',['-v','error','-show_entries',
      'stream=width,height,codec_name:format=duration','-of','json',file],{encoding:'utf8'}));
    const sheet=courier+'-'+variant+'-decoded.jpg', {x,y,w,h:height}=data.bounds;
    execFileSync('ffmpeg',['-v','error','-i',file,'-vf',
      'crop='+w+':'+height+':'+x+':'+y+',fps=2,scale=300:-1,tile=6x5','-frames:v','1',path.join(out,sheet)]);
    receipt.films.push({...data,name,sha256:sha(await readFile(file)),stream,sheet,decodedSha256:sha(await readFile(path.join(out,sheet)))});
    await save();
  }
}

async function standalone(){
  const pin=process.argv[4];
  assert.ok(/^[a-f0-9]{40}$/.test(pin??''),'Standalone qualification requires the immutable candidate commit');
  const {mkdtemp,rm}=await import('node:fs/promises');
  const {createServer}=await import('node:http');
  const scratch=await mkdtemp(path.join(os.tmpdir(),'av20-release-qa-'));
  const dest=path.join(scratch,'standalone');
  const invoke=(script,args)=>JSON.parse(execFileSync('python',['-I','-B',path.join(repo,script),...args],
    {cwd:repo,encoding:'utf8',maxBuffer:8*1024*1024}));
  try{
    receipt.exportBoundaries=invoke('visualizer/prototype/qa/c21-export-viewer-test.py',[
      '--from-revision',pickup,'--to-revision',pin,'--scratch',scratch]);
    const created=invoke('visualizer/export_viewer.py',['--revision',pin,'--destination',dest]);
    assert.equal(created.status,'created');
    const manifest=JSON.parse(await readFile(path.join(dest,'viewer-release.json'),'utf8'));
    assert.equal(manifest.sourceCommit,pin);
    const files=Object.keys(manifest.files);
    const config='prototype/observation-source.json';
    assert.deepEqual(JSON.parse(await readFile(path.join(dest,config),'utf8')),{enabled:false});
    assert.ok(files.includes('prototype/receiving-delivery.mjs'));
    assert.ok(!files.some(f=>/(?:^|\/)(evidence|qa|work-notes|originals|work-orders)(?:\/|$)|\.test\.mjs$/.test(f)));
    const tree=git('ls-tree','-r',pin,'--','visualizer').toString().split('\n');
    const ids=new Map(tree.filter(line=>line.includes('\tvisualizer/')).map(line=>{
      const [meta,file]=line.split('\t');return [file.slice('visualizer/'.length),meta.split(' ')[2]];
    }));
    let bytes=0;
    for(const f of files){
      const raw=await readFile(path.join(dest,f)),record=manifest.files[f];
      assert.equal(raw.length,record.bytes);assert.equal(sha(raw),record.sha256);
      assert.equal(record.gitBlob,ids.get(f));assert.equal(sha(git('cat-file','blob',ids.get(f))),record.sha256);bytes+=raw.length;
    }
    const served=new Set(),missing=[];
    const types={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.json':'application/json','.css':'text/css','.svg':'image/svg+xml','.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.webp':'image/webp'};
    const server=createServer(async(req,res)=>{
      const raw=new URL(req.url,'http://127.0.0.1').pathname.slice(1),file=raw.endsWith('/')?raw+'index.html':raw;
      if(!Object.hasOwn(manifest.files,file)){if(file!=='favicon.ico')missing.push(file);res.writeHead(404).end();return;}
      try{served.add(file);res.writeHead(200,{'Content-Type':types[path.extname(file)]??'application/octet-stream'}).end(await readFile(path.join(dest,file)));}
      catch{res.writeHead(500).end();}
    });
    await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
    const context=await h.browser.newContext({viewport}),errors=[];
    try{
      const page=await context.newPage();
      page.on('pageerror',e=>errors.push(e.message));
      await page.goto('http://127.0.0.1:'+server.address().port+'/prototype/',{waitUntil:'networkidle'});
      await page.waitForFunction(()=>!!window.pixelPreview?.getReceiving);
      await select(page,'receiving-route','desk-drop');await select(page,'courier-variant','reginald:funny-b');
      await click(page,'preview-receiving');
      await page.waitForFunction(()=>pixelPreview.getReceiving().active?.phase==='contact',null,{polling:'raf'});
      await shot(page,'standalone-courier-contact.jpg');
      assert.equal(await page.evaluate(()=>pixelPreview.getObservation()),null);
    }finally{await context.close();await new Promise(resolve=>server.close(resolve));}
    assert.deepEqual(errors,[]);assert.deepEqual(missing,[]);
    receipt.standalone={pin,assets:files.length,bytes,files,served:[...served].sort(),errors,missing,defaultSourceEnabled:false};
  }finally{await rm(scratch,{recursive:true,force:true});}
}

async function run() {
  if(mode==='standalone')return standalone();
  if(mode==='native')return nativeMotion();
  if(mode==='lifecycle')return lifecycle();
  if(mode==='matrix'){await matrix();await save();matrixSheets();return;}
  if(mode==='baseline' || mode==='performance'){
    const order=mode==='baseline'?['base']:['base','current','current','base'];
    for(const workload of ['saved-ledger','work']){
      for(const version of order)await measure(version,workload);
    }
    if(mode==='performance'){
      await measure('current','desk-drop');
      receipt.currentOnlyCourier=summarize(receipt.samples.filter(row=>row.workload==='desk-drop'));
    }
    receipt.summary=Object.fromEntries(['saved-ledger','work'].map(workload=>[
      workload,Object.fromEntries([...new Set(order)].map(version=>[
        version,summarize(receipt.samples.filter(s=>s.version===version&&s.workload===workload))]))]));
    return;
  }
  throw Error('Unsupported qualification mode');
}

try {
  receipt.browser=h.browser.version();
  await run();
  assert.deepEqual(h.errors,[]);
  for(const [file,hash] of Object.entries(h.sources.base))assert.equal(sha(git('show',pickup+':'+file)),hash,file);
  const tree=candidatePin?git('ls-tree','-r',candidatePin,'--','visualizer').toString().trimEnd().split('\n'):[];
  const blobs=new Map(tree.map(line=>{const [meta,file]=line.split('\t');return [file,meta.split(' ')[2]];}));
  const oid=bytes=>createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex');
  if(candidatePin)receipt.pinVerification={commit:candidatePin,served:{}};
  for(const [file,hash] of Object.entries(h.sources.current)){
    const raw=await readFile(path.join(repo,file));
    assert.equal(sha(raw),hash,file+' changed while the browser was running');
    if(candidatePin){
      const object=blobs.get(file);
      assert.ok(object,file+' missing from pinned tree');
      let checkout='canonical';
      if(oid(raw)!==object){
        assert.match(file,/\.(?:js|mjs|html|css|json|svg|md)$/);
        const lf=Buffer.from(raw.toString('utf8').replaceAll('\r\n','\n'));
        assert.equal(oid(lf),object,file+' differs from pinned Git object');
        assert.ok(raw.equals(Buffer.from(lf.toString('utf8').replaceAll('\n','\r\n'))),file+' mixed line endings');
        checkout='crlf';
      }
      receipt.pinVerification.served[file]={gitBlob:object,checkout};
    }
  }
  receipt.completed=true;
} catch(error){receipt.error=String(error.stack);throw error;}
finally{receipt.sources=h.sources;receipt.browserErrors=h.errors;await h.close();await save();}
