// Exercise physical Work navigation through the assembled UI and accepted, authored source cuts.
import assert from 'node:assert/strict';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
import {advance, begin, check, click, configure, provenance, rooms, select, sha, wide} from './polish-d1-browser.mjs';

const output = process.argv[2];
if (!output) throw Error('Usage: node qa/polish-d2-browser.mjs OUTPUT');
const out = path.resolve(output);
const scope = run => ({source:'p40-browser-fixture', run, worker:'authored-worker', queue:'review-desk'});
const snapshot = (seq, facts) => ({kind:'snapshot', seq, facts});
const settled = {received:[], completed:[], reviews:[], dispatched:[], delivered:[],
  workerQueue:{queueId:'worker-pending',pending:[]}, director:false, continuity:false, activity:{phase:'idle'}};
const keys = ['intake','completed','dispatch','review','director','continuity'];
const results = [];
const sources = [];
const evidence = [];

async function importCut(page, run, packets) {
  const cut = {version:2,scope:scope(run),packets};
  const bytes = Buffer.from(JSON.stringify(cut),'utf8');
  await page.locator('#observation-file').setInputFiles({name:run+'.json',mimeType:'application/json',buffer:bytes});
  await page.waitForFunction(run => window.pixelPreview?.getObservation()?.scope.run === run,run,{polling:40});
  const mode = await page.locator('#source-mode').innerText();
  assert.match(mode,/Saved observations/i);
  sources.push({run,sha256:sha(bytes),mode});
}
async function stateFootprint(page) {
  return page.evaluate(() => {
    const a = window.pixelPreview;
    return {
      work:a.getState(), observation:a.getObservation(), discoveries:a.getDiscoveries(),
      counts:document.querySelector('#count-summary').innerText, source:document.querySelector('#source-mode').innerText
    };
  });
}
async function recordTrustedInputs(page) {
  await page.evaluate(() => {
    window.__p40Events = [];
    for (const kind of ['pointerdown','pointerup','pointercancel','click','keydown']) {
      document.addEventListener(kind,e => {
        window.__p40Events.push({kind, trusted:e.isTrusted, pointer:e.pointerType ?? null, key:e.key ?? null,
          target:e.target.closest('button')?.outerHTML.match(/<button[^>]+>/)?.[0] ?? e.target.tagName});
      },{capture:true});
    }
  });
}
async function saveView(page, name) {
  const file = name+'.png';
  const viewport=await page.evaluate(()=>({width:innerWidth,height:innerHeight}));
  const cdp=await page.context().newCDPSession(page);
  let bytes;
  try {
    const frame=await cdp.send('Page.captureScreenshot',{format:'png',fromSurface:true,captureBeyondViewport:false});
    bytes=Buffer.from(frame.data,'base64');
  } finally { await cdp.detach(); }
  assert.deepEqual([bytes.readUInt32BE(16),bytes.readUInt32BE(20)],[viewport.width,viewport.height],file+' captures actual emulated viewport');
  await writeFile(path.join(out,file),bytes);
  evidence.push({file,sha256:sha(bytes),viewport,view:await page.locator('#workstation').getAttribute('viewBox')});
}
async function mobile(context, page) {
  const cdp = await context.newCDPSession(page);
  await cdp.send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await cdp.send('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:5});
  await page.waitForFunction(() => innerWidth===390 && matchMedia('(pointer: coarse)').matches,null,{polling:40});
  return cdp;
}

async function demoCase(page) {
  await configure(page,'pixel');await check(page,'reduced-motion',true);
  for (const outcome of ['local','split']) {
    await select(page,'outcome',outcome);await click(page,'play-cycle');
    await page.evaluate(async()=>{
      for(let step=0;step<720&&pixelPreview.getMotion().busy;step++)await window.__advance(128,32);
      if(pixelPreview.getMotion().busy)throw Error('Authored route failed to settle');
    });
  }
  const before=await stateFootprint(page);
  assert.equal(before.work.received.length,2);
  assert.equal(before.work.completed.length,2);
  assert.equal(before.work.dispatched.length,1);
  assert.equal(before.work.delivered.length,1);
  assert.equal(before.work.reviews.length,1);
  const facets={};
  for (const [key,count] of [['intake',2],['completed',2],['dispatch',1],['review',1],['director',0],['continuity',0]]) {
    await openFacet(page,key);
    const info=await panel(page);
    assert.equal(info.rows.length,count,'demo '+key);
    facets[key]=info.rows.map(r=>r.id);
    if(key==='review')assert.ok(facets[key].every(id=>id.startsWith('review:')));
    await returnToSource(page,key);
  }
  assert.deepEqual(await stateFootprint(page),before);
  results.push({kind:'settled-demo-local-and-split',facets});
}
async function sourceCases(page) {
  const jobs = Array.from({length:57},(_,i) => 'received-'+String(i).padStart(2,'0'));
  const packets = [
    snapshot(1,{...settled,received:jobs,completed:[jobs.at(-1)],reviews:[jobs.at(-1)],
      dispatched:['unbound-slip'],director:true,
      workerQueue:{queueId:'worker-pending',pending:[{submission:'pending-ticket',item:'pending-only',revision:2}]}}),
    {kind:'event',seq:2,type:'dispatched',item:'bound-job',transfer:'dispatched-result'},
    {kind:'event',seq:3,type:'delivered',item:'delivery-job',transfer:'delivery-only'}
  ];
  await importCut(page,'different-identities',packets);
  const before = await stateFootprint(page);
  const filtered = {};
  for (const key of keys) {
    await openFacet(page,key);
    let info = await panel(page);
    assert.ok(info.focused,'focus is inside the Work destination for '+key);
    for (const field of Object.values(scope('different-identities'))) assert.ok(info.text.includes(field),'visible '+key+' scope field '+field);
    if (key==='intake') {
      assert.equal(info.rows.length,50,'first filtered page length');
      await trustedMouse(page,page.locator('#work-next'));
      const second = await panel(page);
      assert.equal(second.rows.length,8,'57 received and one distinct pending identity');
      assert.ok([...info.rows,...second.rows].some(r => (r.id+' '+r.title).includes('pending-only')));
      assert.ok([...info.rows,...second.rows].some(r => (r.id+' '+r.title).includes(jobs.at(-1))));
      filtered.intakePages = [info.rows.length,second.rows.length];
    } else if (key==='completed'||key==='review') {
      assert.equal(info.rows.length,1,'only exact '+key+' membership survives filtering');
      assert.match(info.rows[0].id+' '+info.rows[0].title,/received-56/);
      filtered[key]=info.rows[0].id;
    } else if (key==='dispatch') {
      assert.equal(info.rows.length,2);
      const content=info.rows.map(r=>r.id+' '+r.title+' '+r.details).join(' ');
      assert.match(content,/unbound-slip/);
      assert.match(content,/dispatched-result/);
      assert.doesNotMatch(content,/delivery-only|delivery-job/);
      filtered.dispatch=info.rows.map(r => r.id);
    } else {
      assert.deepEqual(info.rows,[],'role status never becomes a work row');
      assert.match(info.text,key==='director'?/\bactive\b/i:/\binactive\b/i);
    }
    if(key==='completed'||key==='dispatch') {
      const expanded=page.locator('#work-list summary').first();
      await trustedMouse(page,expanded);
      await saveView(page,'saved-'+key+'-panel');
    }
    await returnToSource(page,key);
  }
  assert.notEqual(filtered.completed,filtered.review,'work and queue review keep separate identities');
  assert.deepEqual(await stateFootprint(page),before);
  results.push({kind:'filtered-source-pages-and-role-independence',...filtered});
  const scenarios=[
    {run:'known-empty',packets:[snapshot(5,settled)],key:'review',expect:/\b0\b|no (?:unresolved |open |reported )?reviews?/i,reject:/unavailable|last known/i},
    {run:'missing-review',packets:[snapshot(6,{received:[],completed:[]})],key:'review',expect:/unavailable|unknown|not reported/i},
    {run:'previous-review',packets:[snapshot(7,{...settled,reviews:['retained-note']}),snapshot(8,{completed:[]})],key:'review',expect:/last[ -]known|stale/i,named:'retained-note'},
    {run:'total-only',packets:[snapshot(9,{...settled,received:{total:68},completed:{total:31}})],key:'completed',expect:/\b31\b/},
    {run:'stale-role',packets:[snapshot(10,{...settled,continuity:true}),snapshot(11,{director:false})],key:'continuity',expect:/last[ -]known|stale/i},
    {run:'unknown-role',packets:[snapshot(12,{director:true})],key:'continuity',expect:/unavailable|unknown|not reported/i}
  ];
  for (const row of scenarios) {
    await importCut(page,row.run,row.packets);
    const original = await stateFootprint(page);
    await openFacet(page,row.key);
    const info=await panel(page);
    assert.match(info.text,row.expect,row.run);
    if (row.reject) assert.doesNotMatch(info.text,row.reject);
    if (row.run==='previous-review'||row.run==='stale-role') {
      assert.match(info.text,new RegExp('sequence '+(row.run==='previous-review'?7:10)+'\\b','i'),'visible original facet watermark');
    }
    if (row.named) {
      assert.ok(info.rows.some(r=>(r.id+' '+r.title).includes(row.named)));
    } else {
      assert.ok(info.rows.every(r=>!r.id.match(/^(work|review|transfer):/)),'no fabricated identities in '+row.run);
    }
    if (row.run==='stale-role') await saveView(page,'saved-last-known-role');
    await returnToSource(page,row.key);
    assert.deepEqual(await stateFootprint(page),original,row.run+' navigation preserves source and journal');
    results.push({kind:row.run,key:row.key,visible:info.text,rows:info.rows.map(r=>r.id)});
  }
}

async function maintainedCase(page) {
  const run='maintained-p40', producer='p40-qa', identity=scope(run);
  let seq=1, malformed=false;
  await page.route('**/observation-source.json',route=>route.fulfill({json:{
    enabled:true,version:2,provenance:'fixture',producer,endpoint:'/p40-test-cut.json',scope:identity
  }}));
  await page.route('**/p40-test-cut.json',route=>{
    if (malformed) return route.fulfill({json:{profile:'deliberately-invalid-qa-cut'}});
    const now=Date.now()-10;
    return route.fulfill({json:{
      profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',producer,version:2,scope:identity,recheckpoint:true,
      generatedAt:new Date(now).toISOString(),expiresAt:new Date(now+180000).toISOString(),
      packets:[snapshot(seq,{...settled,reviews:seq===1?[]:['new-review']})]
    }});
  });
  await page.reload({waitUntil:'networkidle'});
  await page.waitForFunction(run=>window.pixelPreview?.getObservation()?.scope.run===run,run,{polling:50});
  await openFacet(page,'review');
  assert.deepEqual((await panel(page)).rows,[]);
  seq=2;
  await page.waitForFunction(()=>pixelPreview.getObservation()?.reviewCount===1,null,{polling:60,timeout:12000});
  const accepted=await panel(page);
  assert.match(accepted.text,/new-review/);
  assert.match(await page.locator('#source-mode').innerText(),/fixture/i);
  malformed=true;
  await page.waitForFunction(()=>/last[ -]known|disconnected|unavailable|reject/i.test(document.querySelector('#source-mode').textContent),null,{polling:60,timeout:12000});
  const stale=await panel(page);
  assert.match(stale.text,/last[ -]known|stale/i);
  assert.match(stale.text,/new-review/);
  results.push({kind:'open-facet-tracks-accepted-and-interrupted-fixture',first:accepted.text,last:stale.text,
    mode:await page.locator('#source-mode').innerText()});
}

function physical(page,key) {
  return page.locator('button[data-status-target="'+key+'"]');
}
async function trustedMouse(page, locator) {
  await locator.evaluate(e=>e.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'}));
  const box=await locator.boundingBox();
  assert.ok(box&&box.width>0&&box.height>0,'pointer destination is visible');
  await page.mouse.click(box.x+box.width/2,box.y+box.height/2);
}
async function openFacet(page,key) {
  await trustedMouse(page,physical(page,key));
  await page.waitForFunction(()=>document.querySelector('.work-panel')?.contains(document.activeElement),null,{polling:40,timeout:3000});
}
async function returnToSource(page,key) {
  await trustedMouse(page,page.locator('#work-return'));
  assert.equal(await physical(page,key).evaluate(e=>e===document.activeElement),true,'focus returns to inspected '+key);
}
async function panel(page) {
  return page.locator('.work-panel').evaluate(el=>({
    focused:el.contains(document.activeElement), text:el.innerText,
    rows:[...el.querySelectorAll('#work-list [data-work-id]')].map(row=>({
      id:row.dataset.workId,title:row.querySelector('summary')?.innerText ?? row.innerText,
      details:row.querySelector('.work-detail')?.textContent ?? ''
    }))
  }));
}

// Authored fixture locations are taken from the painted scene and original plate registration.
const centers = {
  intake:[369,663.5],completed:[1283.5,54],dispatch:[1142.5,482],review:[1033,735],
  director:[457,64],continuity:[1078,64]
};
async function measure(page) {
  return page.evaluate(centers=>{
    const svg=document.querySelector('#workstation'), matrix=svg.getScreenCTM();
    const stage=svg.getBoundingClientRect(), view=svg.viewBox.baseVal;
    return Object.entries(centers).map(([key,[worldX,worldY]])=>{
      const button=document.querySelector('button[data-status-target="'+key+'"]');
      const p=new DOMPoint(worldX,worldY).matrixTransform(matrix);
      const r=button?.getBoundingClientRect();
      const visible=!!button && !button.hidden && !button.disabled && !!r.width && !!r.height;
      const center=visible?{x:r.x+r.width/2,y:r.y+r.height/2}:null;
      const box=visible?{left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height}:null;
      const overStage=p.x>=stage.left&&p.x<stage.right&&p.y>=stage.top&&p.y<stage.bottom;
      const inWorld=worldX>=view.x&&worldX<view.x+view.width&&worldY>=view.y&&worldY<view.y+view.height;
      const at=p=>document.elementFromPoint(p.x,p.y)?.closest('button')===button;
      return {key,visible,enabled:button?.tabIndex>=0&&!button?.disabled,center,box,
        label:button?.getAttribute('aria-label')||button?.textContent?.trim()||'',
        physical:{x:p.x,y:p.y},inWorld,overStage,
        anchorHit:visible&&at(p),centerHit:visible&&at(center),
        error:visible?Math.hypot(center.x-p.x,center.y-p.y):null};
    });
  },centers);
}
function verifyPositions(rows,{wideView=false,coarse=false}={}) {
  for (const t of rows) {
    if (!t.inWorld && !t.visible) continue;
    if (wideView) assert.ok(t.visible,t.key+' is available in the wide view');
    if (!t.visible) continue;
    assert.ok(t.inWorld && t.overStage,t.key+' projected outside the registered art');
    assert.ok(t.label.length>2,t.key+' accessible name');
    assert.ok(t.centerHit && t.anchorHit,t.key+' real target at both measured and art centers: '+JSON.stringify(t));
    if (coarse) assert.ok(t.box.width>=43.9 && t.box.height>=43.9,t.key+' coarse target size');
  }
  for(let i=0;i<rows.length;i++)for(let j=i+1;j<rows.length;j++){
    const a=rows[i],b=rows[j];
    if (!a.visible||!b.visible) continue;
    const width=Math.min(a.box.right,b.box.right)-Math.max(a.box.left,b.box.left);
    const height=Math.min(a.box.bottom,b.box.bottom)-Math.max(a.box.top,b.box.top);
    assert.ok(width<=.25 || height<=.25,'physical targets overlap: '+a.key+' and '+b.key);
  }
}
async function centerStage(page) {
  await page.locator('#workstation').evaluate(el=>el.scrollIntoView({block:'center',inline:'center',behavior:'instant'}));
}
async function wideGeometry(page) {
  for(const cast of Object.keys(rooms)) {
    await configure(page,cast);
    await centerStage(page);
    const rows=await measure(page);
    verifyPositions(rows,{wideView:true});
    assert.ok(rows.every(r=>r.error<2),'wide centers follow registered art for '+cast);
    const hover=[];
    if(cast==='pixel'){
      for(const t of rows){
        await page.mouse.move(t.physical.x,t.physical.y);
        const style=await physical(page,t.key).evaluate(node=>{
          const css=getComputedStyle(node),rgba=css.backgroundColor;
          const matches=rgba.match(/^rgba\([^,]+,[^,]+,[^,]+,\s*([\d.]+)\)$/);
          return {rgba,alpha:rgba==='transparent'?0:matches?Number(matches[1]):1};
        });
        assert.ok(style.alpha<=.2,'hover obscures '+t.key+' artwork: '+style.rgba);
        hover.push({key:t.key,...style});
      }
    }
    results.push({kind:'registered-wide-targets',cast,targets:rows,hover});
  }
}

async function keyboardCase(page) {
  await centerStage(page);
  await page.locator('#workstation').focus();
  const found=[];
  for (let i=0;i<12&&found.length<6;i++) {
    await page.keyboard.press('Tab');
    const active=await page.evaluate(()=>{
      const el=document.activeElement;
      return {key:el?.getAttribute('data-status-target'),focusVisible:el?.matches(':focus-visible'),
        outline:el?getComputedStyle(el).outlineStyle:null};
    });
    if (!active.key) continue;
    assert.ok(active.focusVisible && active.outline!=='none','visible native keyboard focus on '+active.key);
    if (!found.length) await saveView(page,'keyboard-focused-indicator');
    found.push(active.key);
  }
  assert.deepEqual([...new Set(found)].sort(),[...keys].sort(),'all six native Tab stops exactly once');
  await openFacet(page,'intake');
  await openFacet(page,'director');
  await returnToSource(page,'director');
  const key='director';
  const before=await stateFootprint(page);
  await page.keyboard.press('Space');
  assert.ok((await panel(page)).focused,'Space moves focus to the selected Work information');
  await returnToSource(page,key);
  await page.keyboard.press('Enter');
  assert.ok((await panel(page)).focused,'Enter reopens selected Work');
  await page.keyboard.press('Escape');
  assert.equal(await physical(page,key).evaluate(el=>el===document.activeElement),true);
  assert.deepEqual(await stateFootprint(page),before);
  results.push({kind:'native-keyboard-focus-and-return',order:found,space:true,enter:true,escape:true});
}
async function responsiveCase(context,page) {
  await configure(page,'pixel');
  const cdp=await mobile(context,page);
  await centerStage(page);await advance(page,32);
  const geometry=await measure(page);
  verifyPositions(geometry,{wideView:true,coarse:true});
  await recordTrustedInputs(page);
  const before=await stateFootprint(page);
  for(const key of keys) {
    await centerStage(page);
    const target=(await measure(page)).find(t=>t.key===key);
    const {x,y}=target.physical;
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    assert.ok((await panel(page)).focused,'trusted touch opens '+key);
    if(key==='review') await saveView(page,'touch-review-panel');
    await returnToSource(page,key);
  }
  const events=await page.evaluate(()=>window.__p40Events.filter(e=>e.target.includes('data-status-target')));
  assert.equal(events.filter(e=>e.kind==='click'&&e.trusted&&e.pointer==='touch').length,keys.length);
  assert.deepEqual(await stateFootprint(page),before);
  const widths=await page.evaluate(()=>({viewport:innerWidth,document:document.documentElement.scrollWidth}));
  assert.ok(widths.document<=widths.viewport+1,'no mobile page overflow');
  results.push({kind:'six-real-touch-targets',viewport:[390,844],geometry,events,widths});
  await trustedMouse(page,page.locator('#cinema-toggle'));
  const cinemaTargets=[];
  for(const key of keys){
    await centerStage(page);
    const scene=await measure(page);
    verifyPositions(scene,{wideView:true,coarse:true});
    const target=scene.find(t=>t.key===key),{x,y}=target.physical;
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    assert.ok((await panel(page)).focused,'mobile Cinema opens '+key);
    assert.equal(await page.locator('#work-view').inputValue(),key);
    await page.keyboard.press('Escape');
    assert.equal(await physical(page,key).evaluate(el=>el===document.activeElement),true);
    await page.keyboard.press('Enter');
    assert.ok((await panel(page)).focused,'mobile Cinema keyboard reopens '+key);
    await returnToSource(page,key);
    cinemaTargets.push(key);
  }
  const cinemaEvents=await page.evaluate(()=>window.__p40Events.filter(e=>e.kind==='click'&&e.trusted&&e.pointer==='touch'&&e.target.includes('data-status-target')));
  assert.equal(cinemaEvents.length,12);
  assert.equal(await page.locator('#cinema-toggle').getAttribute('aria-pressed'),'true');
  assert.deepEqual(await stateFootprint(page),before);
  results.push({kind:'six-mobile-cinema-touch-and-keyboard-returns',targets:cinemaTargets,trustedTouchCount:6});
}
async function cameraCase(page,action) {
  await configure(page,'pixel');
  await centerStage(page);
  await advance(page,20544);await begin(page,'duck-squeak');
  let chosen,rows,view;
  for(let tick=0;tick<120;tick++){
    await advance(page,64);
    if(await page.evaluate(wide=>pixelPreview.getCamera().phase!=='enter'||document.querySelector('#workstation').getAttribute('viewBox')===wide,wide)) continue;
    rows=await measure(page);
    const visible=rows.filter(r=>r.visible&&r.centerHit&&r.anchorHit);
    if(!visible.length) continue;
    chosen=visible.find(t=>t.key==='review')??visible[0];break;
  }
  assert.ok(chosen,'registered indicator during an actual moving closeup');
  view=await page.locator('#workstation').getAttribute('viewBox');
  assert.notEqual(view,wide);
  verifyPositions(rows);
  const before=await stateFootprint(page);
  const point=chosen.physical;
  await page.mouse.move(point.x,point.y);
  await page.mouse.down();
  assert.equal(await page.locator('#workstation').getAttribute('viewBox'),view);
  await advance(page,192);
  assert.equal(await page.locator('#workstation').getAttribute('viewBox'),view,'held physical press freezes crop');
  if(action==='cancel') {
    const marker=await page.locator('#workstation').boundingBox();
    await page.mouse.move(marker.x+8,marker.y+marker.height-8);
    await page.mouse.up();
    await advance(page,256);
    assert.ok(!(await panel(page)).focused,'drag-away did not open Work');
  } else {
    await page.mouse.up();
    assert.ok((await panel(page)).focused,'single real click opened existing Work');
    await saveView(page,'camera-activation-work');
    await returnToSource(page,chosen.key);
  }
  assert.equal(await page.locator('#workstation').getAttribute('viewBox'),wide);
  assert.deepEqual(await stateFootprint(page),before);
  results.push({kind:'camera-'+action,view,chosen:chosen.key,geometry:rows});
}

async function extraInputs(page,context) {
  await configure(page,'pixel');
  const mouse=[];
  for (const mode of ['normal','cinema']){
    if(mode==='cinema')await trustedMouse(page,page.locator('#cinema-toggle'));
    for(const key of keys){
      await openFacet(page,key);
      assert.equal(await page.locator('#work-view').inputValue(),key);
      await returnToSource(page,key);
      await page.keyboard.press('Enter');
      assert.equal(await page.locator('#work-view').inputValue(),key);
      assert.ok((await panel(page)).focused);
      await page.keyboard.press('Escape');
      assert.equal(await physical(page,key).evaluate(e=>e===document.activeElement),true);
      mouse.push([mode,key]);
    }
  }
  await trustedMouse(page,page.locator('#cinema-toggle'));
  const cdp=await context.newCDPSession(page);
  await cdp.send('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:5});
  for(const [width,height] of [[320,740],[667,375]]){
    await cdp.send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:true});
    await page.waitForFunction(w=>innerWidth===w,width,{polling:40});
    await centerStage(page);await advance(page,64);
    const rows=await measure(page);
    verifyPositions(rows,{wideView:true,coarse:true});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true,'no document overflow '+width);
    results.push({kind:'responsive-target-layout',viewport:[width,height],geometry:rows});
  }
  results.push({kind:'all-six-normal-and-cinema-mouse-and-keyboard',routes:mouse});
}
async function cinemaCase(page) {
  await configure(page,'atlas');
  await trustedMouse(page,page.locator('#cinema-toggle'));
  assert.equal(await page.locator('#cinema-toggle').getAttribute('aria-pressed'),'true');
  await centerStage(page);
  // Projection follows the browser's resize delivery when Cinema changes the stage size.
  await page.locator('.stage-wrap').evaluate(stage => new Promise(resolve => {
    const observer = new ResizeObserver(() => { observer.disconnect(); resolve(); });
    observer.observe(stage);
  }));
  verifyPositions(await measure(page),{wideView:true});
  await openFacet(page,'dispatch');
  assert.equal(await page.locator('#cinema-toggle').getAttribute('aria-pressed'),'true','inspection preserves Cinema');
  await saveView(page,'cinema-dispatch-panel');
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#cinema-toggle').getAttribute('aria-pressed'),'true');
  assert.equal(await physical(page,'dispatch').evaluate(el=>document.activeElement===el),true);
  await trustedMouse(page,page.locator('#inspect-work'));
  const picker=page.locator('#work-view');
  await picker.focus();
  await page.keyboard.press('ArrowDown');
  const first=await picker.inputValue();
  assert.equal(await picker.evaluate(el=>el===document.activeElement),true,'native selector retains keyboard ownership');
  await page.keyboard.press('ArrowDown');
  const second=await picker.inputValue();
  assert.notEqual(first,second,'successive arrows navigate native options');
  await picker.selectOption('continuity');
  const selection=await panel(page);
  assert.match(selection.text,/Continuity/i);
  assert.deepEqual(selection.rows,[]);
  await trustedMouse(page,page.locator('#work-return'));
  assert.equal(await page.locator('#inspect-work').evaluate(el=>el===document.activeElement),true);
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#cinema-toggle').getAttribute('aria-pressed'),'false');
  results.push({kind:'manual-cinema-and-text-alternative',focusRestored:true,inspectionPreservedCinema:true,nativeSelections:[first,second]});
}
async function deskHover(page) {
  await configure(page,'nexus');await centerStage(page);await advance(page,20544);await begin(page,'desk-keepsake');
  const target=page.locator('#desk-object-action');
  for(let i=0;i<120;i++){
    await advance(page,96);
    if(await target.isVisible())break;
  }
  const b=await target.boundingBox();
  assert.ok(b,'eligible existing desk-object target');
  await page.mouse.move(b.x+b.width/2,b.y+b.height/2);
  const bg=await target.evaluate(el=>({rgba:getComputedStyle(el).backgroundColor,hover:el.matches(':hover')}));
  assert.equal(bg.hover,true);
  assert.equal(bg.rgba,'rgba(111, 194, 206, 0.08)');
  results.push({kind:'existing-character-prop-hover',...bg});
}
async function cameraCrop(page) {
  await configure(page,'pixel');await centerStage(page);await advance(page,20544);await begin(page,'duck-squeak');
  let held=false;
  for(let frame=0;frame<110;frame++) {
    await advance(page,96);
    if(await page.evaluate(()=>pixelPreview.getCamera().phase==='hold')){held=true;break;}
  }
  assert.ok(held,'reached actual crop');
  const targets=await measure(page);
  verifyPositions(targets);
  const omitted=targets.filter(r=>!r.inWorld);
  assert.ok(omitted.length,'fixture really crops physical target centers');
  assert.ok(omitted.every(r=>!r.visible),'off-crop targets absent from pointer and focus surface');
  await saveView(page,'held-target-geometry');
  await trustedMouse(page,page.locator('#inspect-work'));
  await page.locator('#work-view').selectOption(omitted[0].key);
  assert.ok((await panel(page)).focused);
  results.push({kind:'cropped-indicators-and-equivalent-work-route',omitted:omitted.map(r=>r.key),targets});
}

await mkdir(out,{recursive:true});
const h=await setup(),pin=await provenance();
pin.harness['polish-d2-browser.mjs']=sha(await readFile(new URL(import.meta.url)));
let completed=false,failure=null;
const tests = [
  ['geometry',async ({page})=>wideGeometry(page)],
  ['keyboard',async ({page})=>keyboardCase(page)],
  ['coarse',async ({page,context})=>responsiveCase(context,page)],
  ['demo',async ({page})=>demoCase(page)],
  ['sources',async ({page})=>sourceCases(page)],
  ['maintained',async ({page})=>maintainedCase(page)],
  ['cinema',async ({page})=>cinemaCase(page)],
  ['extra-inputs',async ({page,context})=>extraInputs(page,context)],
  ['held-crop',async ({page})=>cameraCrop(page)],
  ['desk-hover',async ({page})=>deskHover(page)],
  ['press',async ({page})=>cameraCase(page,'activation')],
  ['cancel',async ({page})=>cameraCase(page,'cancel')]
];
const selected=process.argv.slice(3);
try {
  for(const key of selected) assert.ok(tests.some(([name])=>key===name),'unknown selection '+key);
  for(const [name,run] of tests) {
    if(selected.length&&!selected.includes(name))continue;
    console.log('START '+name);
    const env=await h.pageFor('current',{controlled:true,seed:.69,viewport:{width:1440,height:900}});
    try { await run(env); } finally { await env.context.close(); }
    console.log('PASS '+name);
  }
  assert.deepEqual(h.errors,[]);
  completed=true;
} catch(error) {
  failure=error.stack;
  throw error;
} finally {
  try {
    const receipt={completed,failure,...pin,browser:h.browser.version(),selected,results,sources,evidence,served:h.sources.current,errors:h.errors,
      method:'Headless Chromium on Windows Splatter. Native mouse and keyboard, Chromium-emulated coarse-pointer touch, controlled animation clock, actual SVG screen transform, authored saved and maintained fixture sources.'};
    await writeFile(path.join(out,'qualification.json'),JSON.stringify(receipt,null,2)+'\n');
  } finally { await h.close(); }
}
