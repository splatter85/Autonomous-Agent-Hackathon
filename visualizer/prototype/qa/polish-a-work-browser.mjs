// Independent browser qualification of paper handling, maintenance and source facts.
// Run with the existing Playwright installation. No live producer is contacted.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {createServer} from 'node:http';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const prototype=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const root=path.dirname(prototype);
const output=path.resolve(process.argv[2] || path.join(prototype,'evidence/polish-a/work'));
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || 'playwright');
const mime={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.css':'text/css','.png':'image/png','.jpeg':'image/jpeg','.jpg':'image/jpeg','.svg':'image/svg+xml'};
const sourceCommit=execFileSync('git',['rev-parse','HEAD'],{cwd:prototype,encoding:'utf8'}).trim();
const errors=[],cases=[],gates=[],captures=[],hashes={};
let completed=false;
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
await mkdir(output,{recursive:true});

const scope={source:'fixture-source',run:'polish-a-gates',worker:'fixture-worker',queue:'fixture-review'};
const fixture={enabled:true,version:2,producer:'polish-a-qa',provenance:'fixture',endpoint:'/observed-gates.json',scope};
let publication,nextPoll;
function holdNextPoll() {
  let seen,release;
  const arrived=new Promise(resolve=>{seen=resolve;});
  const gate=new Promise(resolve=>{release=resolve;});
  nextPoll={seen,gate};
  return {arrived,release};
}
function publish(seq,facts,{expired=false}={}) {
  const generated=Date.now()-(expired?15000:5);
  publication={profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',
    producer:fixture.producer,version:2,scope,recheckpoint:true,generatedAt:new Date(generated).toISOString(),
    expiresAt:new Date(generated+(expired?500:240000)).toISOString(),packets:[{kind:'snapshot',seq,facts}]};
}
const server=createServer(async(req,res)=>{
  try {
    const requestPath=new URL(req.url,'http://127.0.0.1').pathname;
    const fixtureMode=requestPath.startsWith('/fixture/');
    if(requestPath==='/observed-gates.json'||(fixtureMode&&requestPath.endsWith('/observation-source.json'))) {
      if (requestPath==='/observed-gates.json' && nextPoll) {
        const held=nextPoll;nextPoll=null;held.seen();await held.gate;
      }
      res.writeHead(200,{'Content-Type':'application/json'}).end(JSON.stringify(requestPath==='/observed-gates.json'?publication:fixture));return;
    }
    const local=requestPath.replace(/^\/(fixture|demo)\//,'/');
    const file=path.resolve(root,'.'+(local.endsWith('/')?local+'index.html':local));
    if(!file.startsWith(root+path.sep)) throw Error('outside viewer');
    const bytes=await readFile(file);
    if(/\.(html|[cm]?js|css|json)$/.test(file))hashes[path.relative(root,file)]=sha(bytes);
    res.writeHead(200,{'Content-Type':mime[path.extname(file)]||'application/octet-stream'}).end(bytes);
  }catch {res.writeHead(404).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const origin='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({headless:true,args:['--mute-audio','--disable-background-timer-throttling']});

async function open(mode) {
  const context=await browser.newContext({viewport:{width:1536,height:1100},deviceScaleFactor:1,reducedMotion:'no-preference'});
  const page=await context.newPage();
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400&&!r.url().endsWith('/favicon.ico')) errors.push(r.status()+' '+r.url());});
  await page.addInitScript(()=>{
    Math.random=()=>.69;
    let now=0,callbacks=[];
    window.requestAnimationFrame=fn=>callbacks.push(fn);
    window.__advance=async(ms)=>{
      for(let i=0;i<Math.ceil(ms/32);i++){
        now+=32;
        const pending=callbacks;callbacks=[];
        for(const fn of pending)fn(now);
        await Promise.resolve();await Promise.resolve();
        if(window.__auditFrame)window.__auditFrame();
        if(i%32===31)await new Promise(resolve=>setTimeout(resolve,0));
      }
    };
  });
  await page.goto(origin+'/'+mode+'/prototype/',{waitUntil:'networkidle'});
  await page.waitForFunction(()=>!!window.pixelPreview?.getDesk,null,{polling:50});
  await page.evaluate(async()=>{
    for(const id of ['idle-motion','auto-rotate','atmosphere-enabled']) {
      const input=document.getElementById(id);input.checked=false;
      input.dispatchEvent(new Event('change',{bubbles:true}));
    }
    await window.__advance(96);
  });
  return {context,page};
}

async function shot(page,name) {
  const file=name+'.jpg',bytes=await page.locator('#workstation').screenshot({
    path:path.join(output,file),type:'jpeg',quality:79});
  captures.push({file,sha256:sha(bytes)});
}
const advance=(page,ms)=>page.evaluate(ms=>window.__advance(ms),ms);
const state=page=>page.evaluate(()=>({task:pixelPreview.getDesk(),work:pixelPreview.getState(),motion:pixelPreview.getMotion(),pose:pixelPreview.getSensory().renderedPose,anchors:pixelPreview.getAnchors()}));
const click=(page,id)=>page.evaluate(id=>document.getElementById(id).click(),id);
const select=(page,id,value)=>page.evaluate(([id,value])=>{const el=document.getElementById(id);el.value=value;el.dispatchEvent(new Event('change',{bubbles:true}));},[id,value]);

async function applyAppearance(page,cast,room) {
  await page.evaluate(([cast,room])=>{document.querySelector('button[data-character="'+cast+'"]').click();document.querySelector('button[data-room="'+room+'"]').click();},[cast,room]);
  await page.waitForFunction(([cast,room])=>{const s=pixelPreview.getMotion();return s.character===cast&&s.room===room&&!pixelPreview.getIdle().appearanceLoading;},[cast,room],{polling:50});
  await advance(page,64);
}

async function maintenance(page,cast,room) {
  const initial=await state(page);
  await select(page,'life-kind','wrist-check');await click(page,'preview-life');
  await advance(page,1728);
  const mid=await state(page);
  assert.equal(mid.task?.stage,'check',cast+' wrist check');assert.equal(mid.task?.preview,true);
  assert.equal(mid.motion.held.paper,undefined);
  assert.deepEqual(mid.work,initial.work);
  assert.ok(Math.abs(mid.pose.rightElbow-initial.pose.rightElbow)>25);
  if(cast==='atlas') {
    assert.equal(mid.pose.gazeX,initial.pose.gazeX);assert.equal(mid.pose.gazeY,initial.pose.gazeY);
    assert.deepEqual(mid.anchors.sceneNeck,initial.anchors.sceneNeck);
  }
  if(cast==='aureus')assert.equal(mid.pose.rightGrip,'open');
  await shot(page,cast+'-'+room+'-maintenance-check');
  await advance(page,1664);
  const after=await state(page);
  assert.equal(after.task,null);
  assert.equal(after.pose.rightElbow,initial.pose.rightElbow);
  assert.deepEqual(after.work,initial.work);
  const sounds=await page.evaluate(()=>pixelPreview.trace().filter(e=>e.kind==='cue'&&e.name==='joint-check').map(e=>e.id));
  assert.equal(sounds.length,1);
  return {stage:mid.task.stage,elbow:mid.pose.rightElbow,grip:mid.pose.rightGrip,restoredElbow:after.pose.rightElbow,jointCues:sounds.length};
}

async function auditWork(page, {cast,outcome,interrupt}) {
  if(interrupt){
    await select(page,'life-kind','wrist-check');await click(page,'preview-life');await advance(page,960);
    assert.equal((await state(page)).task.kind,'wrist-check');
  }
  await page.evaluate(cast=>{
    // These are registered material marks on the unbent artwork. held.point
    // is already in the parent paper's coordinates after the bend; feeding
    // it through the face transform again would count the bend twice.
    const intakeSide=['atlas','aureus'].includes(cast)?'left':'right';
    const materialPinch=intakeSide==='left'?{x:50,y:-15}:{x:50,y:-31};
    const intakePhases=['Reaching for the edge of the sheet','Lifting and reading the assignment','Lowering the sheet onto the work mat'];
    window.__audit={frames:0,pinches:0,maxPinchError:0,maxOwnershipError:0,materialPinch,contactLayers:new Set(),owners:new Set(),stages:[],errors:[],interrupted:new Set()};
    window.__auditFrame=()=>{
      const audit=window.__audit,app=pixelPreview,m=app.getMotion(),held=m.held.paper;
      if(!m.busy)return;
      audit.frames++;
      if(audit.stages.at(-1)!==m.phase)audit.stages.push(m.phase);
      const foreground=app.getDesk();
      if(foreground){if(!foreground.interrupted)audit.errors.push('active entertainment during work');else audit.interrupted.add(foreground.stage);}
      if(!held||!intakePhases.includes(m.phase))return;
      const svg=document.getElementById('workstation'),paper=svg.querySelector('[data-prop="active-paper"]');
      const face=paper.querySelector('[data-paper-shape="flat"]');
      if(face.getAttribute('display')==='none')return;
      const layer=paper.parentElement.dataset.gripLayer;
      audit.contactLayers.add(layer);
      audit.owners.add(held.side);
      const inverse=svg.getScreenCTM().inverse();
      const world=new DOMPoint(materialPinch.x,materialPinch.y).matrixTransform(face.getScreenCTM()).matrixTransform(inverse);
      const owned=new DOMPoint(held.point.x,held.point.y).matrixTransform(paper.getScreenCTM()).matrixTransform(inverse);
      const grip=app.getAnchors()[intakeSide+'Grip'];
      audit.pinches++;audit.maxPinchError=Math.max(audit.maxPinchError,Math.hypot(world.x-grip.x,world.y-grip.y));
      audit.maxOwnershipError=Math.max(audit.maxOwnershipError,Math.hypot(owned.x-grip.x,owned.y-grip.y));
    };
  },cast);
  await select(page,'outcome',outcome);await click(page,'play-cycle');
  assert.ok((await state(page)).motion.busy);
  let pickup=false,inspected=false,lowered=false;
  for(let t=0;t<130000;t+=128){
    await advance(page,128);
    const current=await page.evaluate(()=>{
      const m=pixelPreview.getMotion(),now=pixelPreview.getSensory().animationTime;
      const inspection=pixelPreview.trace().findLast(e=>e.kind==='paper.inspection');
      return {busy:m.busy,phase:m.phase,held:!!m.held.paper,inspection,now};
    });
    if(!pickup&&current.held){await shot(page,cast+'-'+outcome+'-pickup');pickup=true;}
    if(!inspected && current.inspection && current.now-current.inspection.animationMs>=300 && current.phase==='Lifting and reading the assignment'){
      await shot(page,cast+'-'+outcome+'-read');inspected=true;
    }
    if(!lowered&&current.phase==='Lowering the sheet onto the work mat'&&!current.held){await shot(page,cast+'-'+outcome+'-laid');lowered=true;}
    if(!current.busy)break;
  }
  const info=await page.evaluate(()=>{
    const a=window.__audit,s=pixelPreview.getState(),m=pixelPreview.getMotion(),trace=pixelPreview.trace();
    window.__auditFrame=null;
    return {facts:[s.received.length,s.completed.length,s.dispatched.length,s.delivered.length,s.reviews.length],
      phase:s.phase,busy:m.busy,held:Object.keys(m.held),frames:a.frames,pinchFrames:a.pinches,maxPinchError:a.maxPinchError,maxOwnershipError:a.maxOwnershipError,materialPinch:a.materialPinch,
      layers:[...a.contactLayers],owners:[...a.owners],interruptStages:[...a.interrupted],interference:a.errors,
      variant:trace.findLast(e=>e.kind==='paper.inspection')?.variant??null,
      rustles:trace.filter(e=>e.kind==='cue'&&e.id.startsWith('inspect-')).length,
      completedSteps:a.stages,discoveries:pixelPreview.getDiscoveries().discovered};
  });
  const expected={dispatch:[1,1,1,1,0],local:[1,1,0,0,0],review:[1,0,0,0,1],split:[1,1,1,1,1]};
  assert.deepEqual(info.facts,expected[outcome],outcome+' factual semantics');
  assert.equal(info.phase,'idle');assert.equal(info.busy,false);assert.deepEqual(info.held,[]);
  assert.ok(info.pinchFrames>12);assert.ok(info.maxPinchError<.05,JSON.stringify(info));
  assert.ok(info.maxOwnershipError<.05,JSON.stringify(info));
  const intakeSide=['atlas','aureus'].includes(cast)?'left':'right';
  assert.deepEqual(info.layers,[intakeSide]);assert.deepEqual(info.owners,[intakeSide]);
  assert.equal(info.rustles,outcome==='review'?0:1);
  assert.ok(pickup && lowered,'pickup and lay-down must be rendered');
  if (outcome!=='review') assert.ok(inspected&&info.variant,'registered reading sample absent');
  assert.deepEqual(info.interference,[]);assert.equal(info.discoveries,0);
  if(interrupt)assert.ok(info.interruptStages.includes('interrupt-return'));
  return info;
}

async function sourceGates() {
  const idle={received:[],completed:[],reviews:[],director:false,continuity:false,
    activity:{phase:'idle'},workerQueue:{queueId:'fixture-pending',pending:[]}};
  publish(1,idle);
  const {context,page}=await open('fixture');
  async function waitCut(check) {await page.waitForFunction(check,null,{polling:80,timeout:8200});}
  const countBegun=()=>page.evaluate(()=>pixelPreview.trace().filter(e=>e.kind==='desk.begin').length);
  async function block(label,ms=75000){
    const before=await countBegun();
    await advance(page,ms);
    assert.equal(await countBegun(),before,label+' admitted a desk moment');
    assert.equal((await state(page)).task,null);
    gates.push(label);
  }
  try {
    await waitCut(()=>pixelPreview.getObservation()?.phase==='idle'&&pixelPreview.getObservation()?.quality.director==='current');
    await page.locator('#sound-toggle').click();
    await waitCut(()=>pixelPreview.sound.snapshot().enabled && pixelPreview.sound.snapshot().context==='running');
    await advance(page,54000);
    await page.evaluate(async()=>{for(let i=0;i<36 && !pixelPreview.getDesk();i++)await window.__advance(32);});
    const running=await state(page);assert.equal(running.task?.kind,'desk-top');assert.equal(running.task.preview,false);
    gates.push('current complete authored fixture admitted a natural desk event');
    // Hold the next real loopback GET until the oscillator has started, then
    // accept a role-only cut during the 150 ms top pickup sound's natural tail.
    const held=holdNextPoll();
    await page.exposeFunction('__publishRole',()=>{publish(2,{...idle,director:true});held.release();});
    await held.arrived;
    const sound=await page.evaluate(async()=>{
      const app=pixelPreview;
      for(let i=0;i<90 && app.sound.snapshot().active===0;i++)await window.__advance(32);
      const voice=app.sound.trace().findLast(e=>e.name==='top-contact'&&e.disposition==='played');
      const activeBefore=app.sound.snapshot().active;
      await window.__publishRole();
      const deadline=performance.now()+600;
      while(app.getObservation().director!==true && performance.now()<deadline)await new Promise(r=>setTimeout(r,1));
      const accepted=performance.now();
      return {voice:voice?.id,activeBefore,activeAfter:app.sound.snapshot().active,
        msSinceCue:voice?accepted-voice.scheduledMs:null,role:app.getObservation().director,
        idleStillCurrent:app.getIdle().eligible,interrupted:app.getDesk()?.interrupted};
    });
    assert.equal(sound.activeBefore,1,JSON.stringify(sound));
    assert.equal(sound.activeAfter,0,JSON.stringify(sound));
    assert.match(sound.voice,/-pickup$/);assert.ok(sound.role && sound.idleStillCurrent && sound.interrupted);
    assert.ok(sound.msSinceCue>=0 && sound.msSinceCue<150,'voice must be cancelled before its natural tail: '+JSON.stringify(sound));
    gates.push({roleOnlyCutCancelledTopAudio:sound});
    await advance(page,800);await block('active Director');
    publish(3,{...idle,continuity:true});
    await waitCut(()=>pixelPreview.getObservation()?.continuity===true);
    await block('active Continuity');
    publish(4,{...idle,reviews:['r-one']});
    await waitCut(()=>pixelPreview.getObservation()?.reviewCount===1);
    await block('unresolved review');
    const unknown={...idle};delete unknown.director;
    publish(5,unknown);await waitCut(()=>pixelPreview.getObservation()?.quality.director!=='current');
    await block('unknown or last-known Director');
    publish(6,{...idle,received:['job-one'],activity:{phase:'working',item:'job-one'}});
    await waitCut(()=>pixelPreview.getObservation()?.phase==='working');
    await block('active observed assignment');
    publish(7,{...idle,received:['job-one']},{expired:true});
    await waitCut(()=>document.getElementById('source-status').textContent.includes('Last known'));
    await block('expired maintained fixture');
  }finally{await context.close();}
}

try {
  const definitions=[
    {cast:'pixel',room:'bright',outcome:'dispatch',interrupt:true},
    {cast:'nexus',room:'study',outcome:'local'},
    {cast:'atlas',room:'observatory',outcome:'split'},
    {cast:'aureus',room:'conservatory',outcome:'review'},
    {cast:'aureus',room:'bright',outcome:'local'}
  ];
  if(!process.argv.includes('--source-only')){
    for(const def of (process.argv.includes('--smoke')?definitions.slice(0,1):definitions)){
      const {context,page}=await open('demo');
      try{
        await applyAppearance(page,def.cast,def.room);
        const physical=await maintenance(page,def.cast,def.room);
        const work=await auditWork(page,def);
        cases.push({...def,maintenance:physical,...work});
      }finally{await context.close();}
    }
  }
  if(!process.argv.includes('--smoke'))await sourceGates();
  assert.deepEqual(errors,[]);completed=true;
}finally{
  await browser.close();await new Promise(resolve=>server.close(resolve));
  await writeFile(path.join(output,'receipt.json'),JSON.stringify({completed,sourceCommit,browser:browser.version(),method:'Muted installed headless Chromium, 32 ms controlled presentation clock, actual loopback app and original art. Authored maintained fixture only. SVG pinch measured from rendered face through screen CTMs in scene pixels.',sourceHashes:hashes,cases,gates,captures,errors},null,2)+'\n');
}
console.log(JSON.stringify({cases:cases.length,sourceChecks:gates.length,captures:captures.length,errors:errors.length}));
