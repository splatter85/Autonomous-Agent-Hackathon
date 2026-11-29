// Focused P34 tests run through the assembled app and its normal UI.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {setup} from './polish-a-review-browser.mjs';

export const baseline='e1e17ee0df071a55c2392aa8092db85de3897df5';
export const wide='0 0 1536 865';
export const rooms={pixel:'bright',nexus:'study',atlas:'observatory',aureus:'conservatory'};
export const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
export const advance=(page,ms)=>page.evaluate(ms=>window.__advance(ms),ms);
export const click=(page,id)=>page.locator('#'+id).evaluate(e=>e.click());
export const check=(page,id,checked)=>page.locator('#'+id).evaluate((e,v)=>{
  e.checked=v;e.dispatchEvent(new Event('change',{bubbles:true}));
},checked);
export const select=(page,id,value)=>page.locator('#'+id).evaluate((e,v)=>{
  e.value=v;if(e.value!==v)throw Error('Choice unavailable: '+v);
  e.dispatchEvent(new Event('change',{bubbles:true}));
},value);

export async function provenance(){
  const harness={};
  for(const f of ['polish-d1-browser.mjs','polish-d1-native.mjs','polish-a-review-browser.mjs']){
    harness[f]=sha(await readFile(new URL('./'+f,import.meta.url)));
  }
  return {head:execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim(),harness};
}
export async function configure(page,cast,{atmosphere=false}={}){
  for(const [id,v] of [['idle-motion',false],['auto-rotate',false],['office-life',false],
    ['atmosphere-enabled',atmosphere],['reduced-motion',false]])await check(page,id,v);
  if(cast!=='pixel')await page.locator('[data-character="'+cast+'"]').evaluate(e=>e.click());
  if(rooms[cast]!=='bright')await page.locator('.room-picker [data-room="'+rooms[cast]+'"]').evaluate(e=>e.click());
  await page.waitForFunction(([c,r])=>{
    const m=pixelPreview.getMotion();return m.character===c&&m.room===r&&!pixelPreview.getIdle().appearanceLoading;
  },[cast,rooms[cast]],{polling:50});
}
export async function begin(page,action){
  if(action==='work'||action==='pen'){
    if(action==='pen')await check(page,'long-work',true);
    await select(page,'outcome','local');await click(page,'play-cycle');return;
  }
  await check(page,'office-life',true);
  if(action==='window'){
    await check(page,'atmosphere-enabled',true);
    if(await page.evaluate(()=>!!window.__advance))await advance(page,192);
    await page.waitForFunction(()=>!document.querySelector('#preview-atmosphere-event').disabled,null,{polling:50});
    await click(page,'preview-atmosphere-event');
  }else{
    await select(page,'life-kind',action);await click(page,'preview-life');
    assert.equal(await page.evaluate(()=>pixelPreview.getDesk()?.kind),action,'ordinary desk preview started');
  }
}
export async function read(page){
  return page.evaluate(()=>{
    const a=pixelPreview,svg=document.querySelector('#workstation'),desk=a.getDesk(),m=a.getMotion(),c=a.getCamera();
    const anchors=a.getAnchors(),clip=svg.viewBox.baseVal,source=document.querySelector('#source-mode').textContent;
    const point=p=>p&&({x:(p.x-clip.x)/clip.width,y:(p.y-clip.y)/clip.height});
    const crownOffset={pixel:227,nexus:150,atlas:81,aureus:106}[m.character];
    const crown={x:anchors.sceneNeck.x,y:anchors.sceneNeck.y-crownOffset};
    const box=svg.getBoundingClientRect(),physical=document.querySelector('#desk-object-action');
    const projected=desk?.position&&new DOMPoint(desk.position.x,desk.position.y).matrixTransform(svg.getScreenCTM());
    const button=physical.hidden?null:physical.getBoundingClientRect();
    const hitError=button&&projected?Math.hypot(button.x+button.width/2-projected.x,button.y+button.height/2-projected.y):null;
    return {c,view:svg.getAttribute('viewBox'),phase:m.phase,busy:m.busy,paused:m.paused,char:m.character,room:m.room,
      time:a.getSensory().animationTime,source,desk:desk&&{kind:desk.kind,stage:desk.stage,canInteract:desk.canInteract,visible:desk.visible},
      event:svg.querySelector('[data-room-event]')?.getAttribute('data-room-event')??null,
      visible:{crownEstimate:point(crown),neck:point(anchors.sceneNeck),left:point(anchors.leftGrip),right:point(anchors.rightGrip),
        paper:m.props.paper?.visible?point(m.props.paper):null,pen:m.held.pen?point(m.props.pen):null,object:desk?.visible?point(desk.position):null},
      hitError,stageSize:[box.width,box.height],facts:a.getState(),journal:a.getDiscoveries().entries};
  });
}
export function assertWide(s){
  assert.equal(s.c.phase,'wide');assert.equal(s.view,wide);assert.equal(s.c.viewBox,wide);
}
async function until(page,predicate,label,limit=90000){
  for(let elapsed=0;elapsed<=limit;elapsed+=128){
    const s=await read(page);if(predicate(s))return s;
    await advance(page,128);
  }
  const s=await read(page);throw Error(label+' timed out '+JSON.stringify([s.c,s.phase,s.desk,s.event]));
}
async function controlled(h,cast='pixel',warmMs=20544){
  const p=await h.pageFor('current',{controlled:true,seed:.69});
  await configure(p.page,cast);await advance(p.page,warmMs);
  assertWide(await read(p.page));return p;
}
function contained(p,name,margin=.003){
  assert.ok(p&&p.x>=margin&&p.x<=1-margin&&p.y>=margin&&p.y<=1-margin,
    name+' out of shot: '+JSON.stringify(p));
}

async function qualification(out){
  await mkdir(out,{recursive:true});
  const h=await setup({baseline}),pin=await provenance(),samples=[],files=[],checks=[];
  let completed=false,failure=null;
  async function shot(page,key,state){
    const file=key+'.jpg',bytes=await page.locator('#workstation').screenshot({path:path.join(out,file),type:'jpeg',quality:91});
    files.push({file,sha256:sha(bytes),state});
  }
  async function sequence(cast,action){
    const {page,context}=await controlled(h,cast);
    try{
      const first=await read(page);await shot(page,cast+'-'+action+'-wide',first);
      if(cast==='pixel'&&(action==='work'||action==='pen'))await page.evaluate(()=>{
        window.__workFaces=[];
        function sample(){
          const c=pixelPreview.getCamera(),p=pixelPreview.getSensory().renderedPose;
          if(c.phase!=='wide')window.__workFaces.push({ink:document.querySelector('[data-paper-shape="flat"] path[stroke="#365c61"]')?.getAttribute('d'),
            workPhase:pixelPreview.getMotion().phase,width:document.querySelector('#workstation').viewBox.baseVal.width,
            phase:c.phase,view:p.view,weights:p.viewWeights??{[p.view]:1}});
          if(!window.__doneSampling)requestAnimationFrame(sample);
        }
        requestAnimationFrame(sample);
      });
      await begin(page,action);
      const active=await until(page,s=>s.c.phase==='enter','admit '+cast+' '+action);
      const id=active.c.occurrence;assert.ok(id);
      await advance(page,320);const entering=await read(page);
      assert.equal(entering.c.phase,'enter');assert.notEqual(entering.view,wide);
      await shot(page,cast+'-'+action+'-enter',entering);
      const hold=await until(page,s=>s.c.phase==='hold','hold',2200);
      assert.equal(hold.c.occurrence,id);assert.equal(hold.view,hold.c.viewBox);
      assert.ok(Number(hold.view.split(/\s+/)[2])<1536);
      contained(hold.visible.crownEstimate,'cast crown estimate');contained(hold.visible.neck,'neck');
      contained(hold.visible.left,'left grip');contained(hold.visible.right,'right grip');
      if(action==='work'||action==='pen'){
        assert.equal(hold.c.shot,'pen-work');
        contained(hold.visible.paper,'work paper');
        if(hold.c.shot.includes('pen')||hold.c.shot.includes('writing'))contained(hold.visible.pen,'held pen');
      }else if(action==='window')assert.ok(hold.event&&hold.event!=='none','actual painted window event');
      else {assert.equal(hold.desk?.kind,action);assert.equal(hold.desk.visible,true);if(hold.visible.object)contained(hold.visible.object,'held item');}
      await shot(page,cast+'-'+action+'-hold',hold);
      await advance(page,320);const second=await read(page);
      assert.equal(second.view,hold.view,'static during hold');assert.equal(second.c.occurrence,id);
      const release=await until(page,s=>s.c.phase==='return','return',4800);
      await advance(page,352);const releasing=await read(page);assert.equal(releasing.c.phase,'return');
      if(action==='pen')assert.ok(release.time-active.time>=1040&&release.time-active.time<=1400,'witnessed pen work retains its 650/550 ms move and hold');
      await shot(page,cast+'-'+action+'-return',releasing);
      const settled=await until(page,s=>s.c.phase==='wide','settled',2200);assertWide(settled);
      await shot(page,cast+'-'+action+'-settled',settled);
      if(cast==='pixel'&&(action==='work'||action==='pen')){
        const frames=await page.evaluate(()=>{window.__doneSampling=true;return window.__workFaces;});
        const enlarged=frames.filter(f=>f.width<1500);
        assert.ok(enlarged.length>=25,'sampled visible Pixel move');
        assert.ok(frames.every(f=>f.ink?.startsWith('M')&&f.workPhase==='Writing with the nib on the paper'),'every work crop follows a landed nib and returns before thinking');
        const doubled=enlarged.filter(f=>Object.values(f.weights).filter(v=>v>.05).length>1);
        assert.equal(doubled.length,0,'Pixel face stays settled during a visible closeup');
        checks.push({kind:'pixel-face-while-magnified',action,frames:enlarged.length,doubleExposures:doubled.length});
      }
      if(action!=='work'&&action!=='pen'){assert.deepEqual(settled.facts,first.facts);assert.deepEqual(settled.journal,first.journal);}
      if(cast==='pixel'&&action==='duck-squeak'){
        await check(page,'office-life',false);await advance(page,4096);
        await begin(page,'wrist-check');
        for(let t=0;t<6000;t+=512){await advance(page,512);assertWide(await read(page));}
        await check(page,'office-life',false);
        const sinceWide=(await read(page)).time-settled.time;
        await advance(page,56500-sinceWide);
        assertWide(await read(page));await begin(page,'wrist-check');
        const resumed=await until(page,s=>s.c.phase==='hold','fresh wrist after cooldown',5000);
        assert.equal(resumed.c.shot,'wrist-check');
        checks.push({kind:'wide-dominates',startedWideMs:first.time,firstWideAt:settled.time,nextHoldAt:resumed.time,
          suppressedFreshWrist:true,noQueuedReplay:true});
      }
      console.log('controlled sequence',cast,action,hold.c.shot);
      samples.push({cast,action,id,shot:hold.c.shot,hardWideBeforeMs:first.time,
        enter:active.time,hold:hold.time,return:release.time,wide:settled.time,holdView:hold.view});
    }finally{await context.close();}
  }
  async function boundary(kind){
    const {page,context}=await controlled(h);
    try{
      const work=['pause','stop'].includes(kind);
      await begin(page,work?'work':kind.startsWith('physical')?'desk-keepsake':'duck-squeak');
      const active=await until(page,s=>kind.startsWith('physical')?s.c.phase==='enter'&&s.hitError!==null:
        s.c.phase===(kind==='keyboard'?'enter':'hold'),'active before '+kind);
      if(kind.startsWith('physical')){
        const button=page.locator('#desk-object-action');
        assert.ok(active.hitError<2,'transformed target center before focus');
        if(kind==='physical-keyboard')await button.focus();
        else{
          const b=await button.boundingBox();assert.ok(b);
          await page.mouse.move(b.x+b.width/2,b.y+b.height/2);await page.mouse.down();
        }
        const locked=await read(page);assert.notEqual(locked.view,wide);
        await advance(page,256);
        const still=await read(page);assert.equal(still.view,locked.view,'target stays fixed during input');assert.ok(still.hitError<2);
        if(kind==='physical-keyboard')await page.keyboard.press('Enter');else await page.mouse.up();
        const interactions=await page.evaluate(()=>pixelPreview.trace().filter(e=>e.kind==='desk.interact').length);
        assert.equal(interactions,1,'one actual physical activation');
      }else if(kind==='pause')await click(page,'pause-cycle');
      else if(kind==='stop')await click(page,'stop-cycle');
      else if(kind==='hidden')await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'));});
      else if(kind==='reduced')await page.emulateMedia({reducedMotion:'reduce'});
      else if(kind==='toggle')await click(page,'auto-cinematics');
      else if(kind==='keyboard')await page.keyboard.press('Tab');
      else if(kind==='work'){await begin(page,'work');assert.equal((await read(page)).busy,true);}
      else if(kind==='source'){
        await click(page,'load-example');await page.waitForFunction(()=>!!pixelPreview.getObservation(),null,{polling:40});
        assert.match((await read(page)).source,/Saved observations/i);
      }
      if(kind==='reduced')await page.waitForFunction(()=>document.querySelector('#reduced-motion').checked,null,{polling:40});
      const after=await read(page);assertWide(after);
      if(kind==='pause')assert.equal(after.paused,true);
      if(kind==='stop')assert.equal(after.busy,false);
      if(['source','hidden','reduced','toggle','stop','pause'].includes(kind)){
        await advance(page,61000);assertWide(await read(page));
      }
      if(kind==='toggle'){
        await page.reload({waitUntil:'networkidle'});
        assert.equal(await page.locator('#auto-cinematics').getAttribute('aria-pressed'),'false');
        await configure(page,'pixel');await advance(page,61000);await begin(page,'duck-squeak');await advance(page,4300);
        assertWide(await read(page));
      }
      checks.push({kind,active:active.c,resetBeforeNextAnimation:after.time===active.time,source:after.source});
    }finally{await context.close();}
  }
  async function maintained(mode){
    const {page,context}=await h.pageFor('current',{controlled:true,seed:.925});
    const scope={source:'p34-fixture',run:'cut',worker:'fixture-worker',queue:'fixture-queue'};
    let generation=1;
    const empty={received:[],completed:[],dispatched:[],delivered:[],reviews:[],workerQueue:{queueId:scope.queue,pending:[]},
      activity:{phase:'idle'},director:false,continuity:false};
    try{
      await page.route('**/observation-source.json',r=>r.fulfill({json:{enabled:true,version:2,producer:'p34-qa',provenance:'fixture',endpoint:'/p34-fixture.json',scope}}));
      await page.route('**/p34-fixture.json',r=>{
        const now=Date.now()-10;
        if(generation===2&&mode==='stale')return r.fulfill({json:{profile:'malformed-authored-test-cut'}});
        const facts=generation===1?empty:{...empty,reviews:['source-review']};
        return r.fulfill({json:{profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',producer:'p34-qa',version:2,scope,
          recheckpoint:true,generatedAt:new Date(now).toISOString(),expiresAt:new Date(now+180000).toISOString(),packets:[{kind:'snapshot',seq:generation,facts}]}});
      });
      await page.reload({waitUntil:'networkidle'});
      await page.waitForFunction(()=>pixelPreview.getObservation()?.phase==='idle',null,{polling:60});
      await configure(page,'pixel');await check(page,'office-life',true);
      const before=await read(page);
      let active=null;
      for(let t=0;t<1200000;t+=512){
        await advance(page,512);const s=await read(page);
        if(s.c.phase==='hold'){active=s;break;}
      }
      assert.ok(active,'naturally admitted camera on fresh, idle maintained fixture');
      generation=2;
      if(mode==='stale')await page.waitForFunction(()=>/last known|last-known|disconnected|unavailable|rejected/i.test(document.querySelector('#source-mode').textContent),null,{polling:40,timeout:7000});
      else await page.waitForFunction(()=>pixelPreview.getObservation()?.reviewCount===1,null,{polling:40,timeout:7000});
      const interrupted=await read(page);
      assert.equal(interrupted.time,active.time,'feed callback before next presentation frame');assertWide(interrupted);
      await advance(page,70000);const settled=await read(page);
      assertWide(settled);assert.deepEqual(settled.facts,before.facts);
      checks.push({kind:'maintained-'+mode,shot:active.c.shot,source:settled.source,at:interrupted.time,sameClock:true});
    }finally{await context.close();}
  }
  async function cinema(){
    const {page,context}=await controlled(h);
    try{
      await page.locator('#cinema-toggle').click();
      assert.equal(await page.locator('main').evaluate(e=>e.classList.contains('workshop-cinema')),true);
      assert.equal(await page.locator('#cinema-toggle').getAttribute('aria-pressed'),'true');
      assert.equal(await page.locator('#auto-cinematics').getAttribute('aria-pressed'),'true');
      await page.keyboard.press('Escape');assert.equal(await page.locator('#cinema-toggle').getAttribute('aria-pressed'),'false');
      assert.equal(await page.locator('#cinema-toggle').evaluate(e=>e===document.activeElement),true);
      checks.push({kind:'manual-cinema',keyboardReturn:true});
    }finally{await context.close();}
  }
  try{
    for(const [cast,other] of Object.entries({pixel:'duck-squeak',nexus:'desk-keepsake',atlas:'wrist-check',aureus:'window'})){
      for(const action of ['work',other])await sequence(cast,action);
    }
    await sequence('pixel','pen');
    for(const kind of ['pause','stop','hidden','reduced','toggle','keyboard','work','source','physical-keyboard','physical-pointer'])await boundary(kind);
    await maintained('review');await maintained('stale');await cinema();assert.deepEqual(h.errors,[]);completed=true;
  }catch(e){failure=e.stack;throw e;}finally{
    try{await writeFile(path.join(out,'browser.json'),JSON.stringify({completed,failure,...pin,browser:h.browser.version(),
      method:'Actual Chromium, controlled presentation clock in 32 ms frames. Hidden is a synthetic visibilitychange. Saved observations use the checked-in fixture.',samples,files,checks,sources:h.sources.current,errors:h.errors},null,2)+'\n');}
    finally{await h.close();}
  }
  console.log(JSON.stringify({sequences:samples.length,stills:files.length,boundaries:checks.length}));
}
async function edges(out){
  await mkdir(out,{recursive:true});
  const h=await setup({baseline}),pin=await provenance(),checks=[];
  let completed=false,failure=null;
  try{
    for(const which of ['resize','blur','bfcache-handlers','dispose','os-overrides-checkbox','touch']){
      const {page,context}=await controlled(h);
      try{
        let cdp=null;
        if(which==='touch'){
          cdp=await context.newCDPSession(page);
          await cdp.send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
          await cdp.send('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:5});
          await page.waitForFunction(()=>innerWidth===390&&matchMedia('(pointer: coarse)').matches,null,{polling:50});
          await page.locator('#workstation').evaluate(e=>e.scrollIntoView({block:'center'}));
          await page.evaluate(()=>{
            window.__touches=[];
            for(const kind of ['pointerdown','pointerup','click'])document.addEventListener(kind,e=>{
              window.__touches.push({kind,pointer:e.pointerType,target:e.target.id,trusted:e.isTrusted});
            },{capture:true});
          });
          await begin(page,'desk-keepsake');
          const active=await until(page,s=>s.c.phase==='enter'&&s.hitError!==null&&s.view!==wide,'touchable moving target');
          const button=page.locator('#desk-object-action'),box=await button.boundingBox(),x=box.x+box.width/2,y=box.y+box.height/2;
          assert.ok(x>=0&&x<=390&&y>=0&&y<=844&&active.hitError<2);
          await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
          const down=await read(page);assert.equal(down.view,active.view);
          await advance(page,160);const held=await read(page);assert.equal(held.view,active.view);
          await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
          await page.waitForFunction(()=>pixelPreview.trace().some(e=>e.kind==='desk.interact'),null,{polling:40});
          const after=await read(page);assertWide(after);
          const touch=await page.evaluate(()=>window.__touches);
          assert.ok(touch.some(e=>e.kind==='pointerdown'&&e.pointer==='touch'&&e.trusted));
          assert.ok(touch.some(e=>e.kind==='click'&&e.target==='desk-object-action'&&e.trusted));
          const control=await page.locator('#auto-cinematics').boundingBox();
          assert.ok(control&&control.x>=0&&control.x+control.width<391,'toggle available at 390 CSS px');
          checks.push({which,viewport:[390,844],target:{x,y,width:box.width,height:box.height},hitError:active.hitError,events:touch});
          continue;
        }
        await begin(page,'duck-squeak');
        const active=await until(page,s=>s.c.phase==='hold','active before '+which);
        if(which==='resize'){
          await page.setViewportSize({width:900,height:700});
          await page.waitForFunction(()=>pixelPreview.getCamera().phase==='wide',null,{polling:40});
        }else if(which==='blur')await page.evaluate(()=>window.dispatchEvent(new FocusEvent('blur')));
        else if(which==='bfcache-handlers'){
          await page.evaluate(()=>window.dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true})));
          assertWide(await read(page));
          await page.evaluate(()=>window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true})));
        }else if(which==='dispose')await page.evaluate(()=>{pixelPreview.dispose();pixelPreview.dispose();});
        else{
          await page.emulateMedia({reducedMotion:'reduce'});
          await page.waitForFunction(()=>document.querySelector('#reduced-motion').checked,null,{polling:50});
          await check(page,'reduced-motion',false);
          const gate=await page.evaluate(()=>({app:pixelPreview.getCamera().reduced,os:matchMedia('(prefers-reduced-motion: reduce)').matches,checkbox:document.querySelector('#reduced-motion').checked}));
          assert.deepEqual(gate,{app:true,os:true,checkbox:false});
          await advance(page,61824);await begin(page,'work');await advance(page,17280);
        }
        const after=await read(page);assertWide(after);
        checks.push({which,active:active.c.shot,restored:after.view,reason:after.c.reason});
      }finally{await context.close();}
    }
    assert.deepEqual(h.errors,[]);completed=true;
  }catch(e){failure=e.stack;throw e;}finally{
    try{await writeFile(path.join(out,'edges.json'),JSON.stringify({completed,failure,...pin,browser:h.browser.version(),
      method:'Chromium mobile metrics, trusted CDP touch and measured coarse pointer media at 390x844. OS reduced-motion emulation with checkbox forced off. Window blur and BFCache pagehide/pageshow lifecycle events are synthetic.',checks,sources:h.sources.current,errors:h.errors},null,2)+'\n');}
    finally{await h.close();}
  }
  console.log(JSON.stringify({edges:checks.length}));
}
if(process.argv[1]&&fileURLToPath(import.meta.url)===path.resolve(process.argv[1])){
  if(!process.argv[2])throw Error('Usage: node qa/polish-d1-browser.mjs OUTPUT');
  if(process.argv.includes('--edges'))await edges(path.resolve(process.argv[2]));
  else await qualification(path.resolve(process.argv[2]));
}
