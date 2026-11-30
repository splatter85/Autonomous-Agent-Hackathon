// Independent native scene/board review. Only public synthetic controls and actual painted SVG anchors.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,readFile,readdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {CAPTURE_RECIPES} from '../test-studio-inspector.mjs';
import {setup} from './polish-a-review-browser.mjs';

const [directory,...selection]=process.argv.slice(2);
if(!directory)throw Error('Usage: node qa/polish-g-desk-pop-review.mjs EMPTY_OUTPUT [pixel nexus atlas aureus]');
const out=path.resolve(directory);await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const host=await setup(),hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const report={browser:host.browser.version(),cases:[],errors:host.errors},pairings=[['pixel','bright'],['nexus','study'],['atlas','observatory'],['aureus','conservatory']];
const marks=CAPTURE_RECIPES['office.desk-pop'];
const {context,page}=await host.pageFor('current',{controlled:true,viewport:{width:1536,height:1010}}),scratch=await context.newPage();
const step=ms=>page.evaluate(ms=>window.__advance(ms,16),ms);
async function observe(){
  return page.evaluate(()=>{
    const life=pixelPreview.getLife(),w=document.querySelector('#workstation'),inverse=w.getScreenCTM().inverse();
    const point=(n,x=0,y=0)=>{const p=new DOMPoint(x,y).matrixTransform(inverse.multiply(n.getScreenCTM()));return {x:p.x,y:p.y};};
    const find=s=>w.querySelector(s);
    const fromNode=n=>n?point(n,n.cx?.baseVal.value??0,n.cy?.baseVal.value??0):null;
    const board=find('[data-desk-pop-board]'),tags={};
    for(const side of ['left','right']){
      const chain=find('[data-board-chain-end="'+side+'"]'),lug=find('[data-board-lug="'+side+'"]'),roof=find('[data-board-roof="'+side+'"]');
      if(chain&&lug&&roof){const a=fromNode(chain),b=fromNode(lug),r=fromNode(roof),expected=life.scoreboard.anchors[side].roof;
        tags[side]={chain:a,lug:b,roof:r,error:Math.hypot(a.x-b.x,a.y-b.y),roofError:Math.hypot(r.x-expected.x,r.y-expected.y)};}
    }
    const effect=find('[data-ceiling-impact]'),flash=find('[data-pop-puff]'),caseNode=find('[data-desk-pop-casing]');
    return {time:pixelPreview.getSensory().animationTime,shot:life.shot,scoreboard:life.scoreboard,count:life.deskPops,foreground:life.foreground,
      boardCount:Number(find('[data-board-count]')?.textContent?.trim()??0),board:!!board,tagged:tags,
      flash:Number(flash?.getAttribute('opacity')??0),impact:effect&&point(effect),
      casing:caseNode&&getComputedStyle(caseNode).display!=='none'?fromNode(caseNode):null,
      chips:[...w.querySelectorAll('[data-ceiling-chip]')].map(el=>({p:point(el),opacity:Number(el.getAttribute('opacity'))})),
      dust:[...w.querySelectorAll('[data-ceiling-dust]')].map(el=>({p:point(el),opacity:Number(el.getAttribute('opacity'))})),
      contact:!!find('[data-ceiling-contact]'),
      held:Object.keys(pixelPreview.getMotion().held),observation:pixelPreview.getObservation()};
  });
}
async function advanceToMark(){
  return page.evaluate(async()=>{
    const phases=[],counts=[],seen=new Set();let earliestShot=null;
    for(let i=0;i<1500;i++){
      const status=visualizerStudio.status(),life=pixelPreview.getLife(),phase=life.scoreboard.phase;
      if(!seen.has(phase)){seen.add(phase);phases.push({phase,time:pixelPreview.getSensory().animationTime,board:life.scoreboard});}
      if(!counts.length||counts.at(-1).count!==life.deskPops)counts.push({time:pixelPreview.getSensory().animationTime,count:life.deskPops});
      if(life.shot?.fired&&!earliestShot){
        const w=document.querySelector('#workstation'),source=w.querySelector('[data-desk-pop-muzzle]'),m=w.getScreenCTM().inverse().multiply(source.getScreenCTM());
        const at=(x,y)=>{const p=new DOMPoint(x,y).matrixTransform(m);return {x:p.x,y:p.y};};
        earliestShot={time:pixelPreview.getSensory().animationTime,shot:life.shot,screen:at(0,0),directionMark:at(0,-1)};
      }
      if(status.error||status.capture?.reached||!status.running)return {status,phases,counts,earliestShot};
      await window.__advance(16,16);
    }
    throw Error('The public capture did not settle');
  });
}
async function crop(rect){
  const clip=await page.evaluate(({x,y,width,height})=>{
    const m=document.querySelector('#workstation').getScreenCTM(),a=new DOMPoint(x,y).matrixTransform(m),b=new DOMPoint(x+width,y+height).matrixTransform(m);
    return {x:Math.max(0,Math.floor(a.x)),y:Math.max(0,Math.floor(a.y)),width:Math.ceil(b.x)-Math.max(0,Math.floor(a.x)),height:Math.ceil(b.y)-Math.max(0,Math.floor(a.y))};
  },rect);
  return page.screenshot({clip,type:'png',animations:'allow'});
}
async function compare(first,second) {
  return scratch.evaluate(async images=>{
    const pixels=await Promise.all(images.map(async image=>{
      const bitmap=await createImageBitmap(await (await fetch('data:image/png;base64,'+image)).blob());
      const c=document.createElement('canvas');c.width=bitmap.width;c.height=bitmap.height;
      const ctx=c.getContext('2d');ctx.drawImage(bitmap,0,0);bitmap.close();return ctx.getImageData(0,0,c.width,c.height).data;
    }));
    let changed=0;for(let i=0;i<pixels[0].length;i+=4){
      if([0,1,2].some(j=>Math.abs(pixels[0][i+j]-pixels[1][i+j])>=16))changed++;
    }
    return changed;
  },[first,second].map(buf=>buf.toString('base64')));
}
async function visiblePixels(rect,selector){
  const before=await crop(rect);
  const hidden=await page.addStyleTag({content:selector+'{visibility:hidden!important}'});
  try{return await compare(before,await crop(rect));}finally{await hidden.evaluate(el=>el.remove());}
}
async function sheet(frames,name){
  const jpg=await scratch.evaluate(async frames=>{
    const imgs=await Promise.all(frames.map(async f=>{const i=new Image();i.src='data:image/png;base64,'+f.bytes;await i.decode();return i;}));
    const w=385,h=242,c=document.createElement('canvas');c.width=w*2;c.height=(h+29)*Math.ceil(imgs.length/2);const g=c.getContext('2d');
    g.fillStyle='#182421';g.fillRect(0,0,c.width,c.height);g.fillStyle='#f8f0dc';g.font='15px Arial';
    imgs.forEach((im,i)=>{const x=i%2*w,y=Math.floor(i/2)*(h+29),k=Math.min(w/im.width,h/im.height);g.fillText(frames[i].label,x+9,y+21);g.drawImage(im,x+(w-k*im.width)/2,y+29+(h-k*im.height)/2,k*im.width,k*im.height);});
    return c.toDataURL('image/jpeg',.92).split(',')[1];
  },frames.map(({label,data})=>({label,bytes:data.toString('base64')})));
  await writeFile(path.join(out,name),Buffer.from(jpg,'base64'));
}
const gap=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
async function runCase(character,room){
  let event=null,generation=null,witness=null;const rows=[],transitions=[],frames=[];
  for(const [i,mark] of marks.entries()){
    if(!i)await page.evaluate(({character,room,ms})=>visualizerStudio.run('office.desk-pop',{character,room,sound:false,captureAtMs:ms}),{character,room,ms:mark.ms});
    else await page.evaluate(ms=>visualizerStudio.command('capture-next',ms),mark.ms);
    const sampled=await advanceToMark(),s=sampled.status,g=await observe();
    assert.ok(!s.error&&s.running&&s.paused&&s.capture?.reached,JSON.stringify({error:s.error,phase:s.phase,capture:s.capture}));
    assert.ok(Math.abs(s.capture.elapsedMs-mark.ms)<1e-6&&Math.abs(s.deskPop.elapsedMs-mark.ms)<1e-6);
    generation??=s.generation;assert.equal(s.generation,generation);event??=s.deskPop.id;assert.equal(s.deskPop.id,event);
    assert.equal(s.source,'synthetic-only');assert.equal(g.observation,null);assert.deepEqual(g.held,[]);
    witness??=sampled.earliestShot;
    if(g.board){
      assert.equal(g.boardCount,g.count);assert.equal(g.count,1);
      for(const side of ['left','right'])assert.ok(g.tagged[side]?.error<.15&&g.tagged[side].roofError<.15,character+' '+side+' chain/lug: '+JSON.stringify(g.tagged[side]));
    }
    if(mark.ms===1880){
      assert.ok(g.shot.fired&&g.flash>.15&&witness);assert.equal(g.scoreboard.started,g.shot.shotTime);
      assert.ok(gap(witness.screen,witness.shot.origin)<1.5,character+' marker at first frame');
      frames.push({label:'Flash · '+mark.ms+' ms',data:await crop({x:g.shot.origin.x-95,y:g.shot.origin.y-84,width:212,height:153})});
    }
    if(mark.ms===1970){
      assert.ok(g.shot.casing?.visible&&g.casing,'Casing has a rendered element');
      const region={x:g.casing.x-31,y:g.casing.y-27,width:62,height:54};
      g.casingPixels=await visiblePixels(region,'[data-desk-pop-casing]');assert.ok(g.casingPixels>12,'Casing is visible in the production stack');
      frames.push({label:'Casing · '+mark.ms+' ms',data:await crop({x:g.casing.x-76,y:g.casing.y-58,width:145,height:101})});
    }
    if(mark.ms===2250){
      assert.ok(g.impact&&g.shot.impact&&!g.contact&&g.impact.y<0);
      assert.ok(g.chips.filter(f=>f.opacity&&f.p.y>0).length>=8);
      assert.ok(g.dust.every(f=>!f.opacity));
      assert.ok(gap(g.shot.hit,g.impact)<1.2,'offscreen fallout origin');
      // Compare two independently drawn screen landmarks with the first
      // rendered frame of the animation, including the pose of its moving arm.
      const a=witness.screen,b=witness.directionMark,v={x:b.x-a.x,y:b.y-a.y};
      g.screenAlignment=Math.abs((g.impact.x-a.x)*v.y-(g.impact.y-a.y)*v.x)/Math.hypot(v.x,v.y);
      assert.ok(g.screenAlignment<1.5,'screen impact alignment '+g.screenAlignment);
      frames.push({label:'Falling fragments · '+mark.ms+' ms',data:await crop({x:g.impact.x-125,y:0,width:250,height:195})});
    }
    if(mark.ms===3300){
      assert.ok(g.dust.some(f=>f.opacity&&f.p.y>0)&&g.chips.every(f=>!f.opacity));
      const region={x:g.impact.x-100,y:0,width:200,height:145};
      frames.push({label:'Fine drifting dust · '+mark.ms+' ms',data:await crop(region)});
    }
    if(mark.ms===5000){
      assert.equal(g.foreground,null);assert.equal(g.shot,null);assert.equal(g.scoreboard.phase,'holding');assert.ok(g.board);
      const snap=await page.evaluate(async()=>{const f=await visualizerStudio.capture();return {bytes:f.blob.size,metadata:f.metadata};});
      assert.equal(snap.metadata.ownership.deskPop.witness.id,event);assert.equal(snap.metadata.targetMs,mark.ms);assert.ok(snap.bytes>20000);
      const p=g.scoreboard.position,region={x:p.x-81,y:Math.max(0,p.y-163),width:162,height:p.y+85-Math.max(0,p.y-163)};
      g.painted={};for(const [key,selector] of [['digits','[data-board-digit]'],['left','[data-board-chain="left"]'],['right','[data-board-chain="right"]']]){
        g.painted[key]=await visiblePixels(region,selector);assert.ok(g.painted[key]>45,character+' '+key+' pixels '+g.painted[key]);
      }
      frames.push({label:'Digital total · '+mark.ms+' ms',data:await crop(region)});
      g.png={bytes:snap.bytes,variant:snap.metadata.ownership.deskPop.variant};
    }
    if(mark.ms===12300)assert.equal(g.scoreboard.phase,'holding');
    if(mark.ms===13000){
      assert.equal(g.scoreboard.phase,'retracting');const p=g.scoreboard.position;
      frames.push({label:'Retracting · '+mark.ms+' ms',data:await crop({x:p.x-130,y:Math.max(0,p.y-90),width:260,height:157})});
    }
    if(mark.ms===13800){assert.equal(g.scoreboard.phase,'absent');assert.equal(g.board,false);assert.equal(g.count,1);}
    transitions.push(...sampled.phases);rows.push({ms:mark.ms,stage:s.phase,...g});
  }
  await page.evaluate(()=>visualizerStudio.command('resume'));await step(150);
  assert.equal(await page.evaluate(()=>visualizerStudio.status().running),false);await sheet(frames,character+'-desk-pop.jpg');
  const phases=transitions.filter((v,i)=>!i||v.phase!==transitions[i-1].phase);
  assert.deepEqual(phases.map(p=>p.phase),['absent','descending','holding','retracting','absent']);
  const durations={descent:phases[2].time-phases[1].time,hold:phases[3].time-phases[2].time,retract:phases[4].time-phases[3].time};
  for(const [key,expected] of [['descent',800],['hold',10000],['retract',760]])assert.ok(Math.abs(durations[key]-expected)<=17,key+': '+durations[key]);
  return {character,room,event,witness,rows,transitions:phases,durations};
}
async function normalLifecycle(){
  const {page:p,context:c}=await host.pageFor('current',{controlled:true,viewport:{width:1536,height:1010}});
  try{
    const clock=(ms,delta=16)=>p.evaluate(({ms,delta})=>window.__advance(ms,delta),{ms,delta});
    const turn=(name,value)=>p.evaluate(({name,value})=>{const el=document.getElementById(name);
      if(el.type==='checkbox')el.checked=value;else el.value=value;el.dispatchEvent(new Event('change',{bubbles:true}));},{name,value});
    await turn('idle-motion',false);await turn('auto-rotate',false);await turn('office-life',true);
    await turn('atmosphere-enabled',false);await turn('reduced-motion',false);await clock(128);
    const begin=async()=>{
      await p.evaluate(()=>{const e=document.getElementById('life-kind');e.value='desk-pop';document.getElementById('preview-life').click();});
      await clock(64);assert.equal(await p.evaluate(()=>pixelPreview.getLife().foreground),'desk-pop');
    };
    const until=async (phase,delta=16)=>{
      return p.evaluate(async({phase,delta})=>{
        for(let i=0;i<1600;i++){
          const v=pixelPreview.getLife(),now=pixelPreview.getSensory().animationTime;
          if((phase==='ready'&&v.shot?.fired)||(phase==='holding'&&v.foreground===null&&v.scoreboard.phase==='holding')||
             (phase==='finished'&&v.foreground===null&&v.scoreboard.phase==='absent')){
            return {time:now,shot:v.shot,board:v.scoreboard,count:v.deskPops,props:document.querySelectorAll('[data-celebration="desk-pop"],[data-desk-pop-casing],[data-desk-pop-board],[data-ceiling-impact]').length};
          }
          await window.__advance(delta,delta);
        }
        throw Error('Natural viewer did not reach '+phase);
      },{phase,delta});
    };
    const before=await p.evaluate(()=>({work:pixelPreview.getState(),observation:pixelPreview.getObservation(),discovery:pixelPreview.getDiscoveries()}));
    const samples=[];
    for(let i=0;i<4;i++){
      await begin();const delta=i===2?113:16,shot=await until('ready',delta),held=await until('holding',delta),finish=await until('finished',delta);
      assert.equal(shot.count,i+1);assert.equal(held.count,i+1);assert.equal(finish.count,i+1);assert.equal(finish.props,0);
      assert.equal(shot.board.started,shot.shot.shotTime);assert.equal(held.board.phase,'holding');
      assert.ok(held.board.holdUntil-held.board.started>=10000);
      samples.push({delta,shot,held,finish});
    }
    assert.ok(new Set(samples.map(s=>s.shot.shot.variant)).size>=2,'Per-occurrence visual variation');
    const after=await p.evaluate(()=>({work:pixelPreview.getState(),observation:pixelPreview.getObservation(),discovery:pixelPreview.getDiscoveries()}));
    assert.deepEqual(after,before);
    await begin();await clock(1056);const provisional=await p.evaluate(()=>pixelPreview.getLife());
    assert.equal(provisional.deskPops,4);assert.equal(provisional.scoreboard.visible,false);
    await p.evaluate(()=>document.getElementById('stop-cycle').click());await clock(128);
    const stopped=await until('finished');assert.equal(stopped.count,4);assert.equal(stopped.props,0);
    return {samples,before,after,stopped};
  }finally{await c.close();}
}
async function panelInterruptions(){
  const clean=[];
  for(const action of ['stop','stop-behind-trim','replace','reduced','hidden','room','life-off','cast']){
    const {page:p,context:c}=await host.pageFor('current',{controlled:true,viewport:{width:1260,height:900}});
    try{
      const setup=await p.evaluate(async action=>{
        for(const [id,set] of [['office-life',true],['idle-motion',false],['auto-rotate',false],['atmosphere-enabled',false]]){
          const e=document.getElementById(id);e.checked=set;e.dispatchEvent(new Event('change',{bubbles:true}));
        }
        await window.__advance(128,16);document.getElementById('life-kind').value='desk-pop';document.getElementById('preview-life').click();
        for(let i=0;i<1000;i++){
          await window.__advance(16,16);const l=pixelPreview.getLife();
          const atCut=action==='stop-behind-trim'?l.scoreboard.phase==='retracting'&&!l.scoreboard.visible:l.scoreboard.phase==='holding';
          if(!l.foreground&&atCut)return {board:l.scoreboard,count:l.deskPops,facts:pixelPreview.getObservation()};
        }
        throw Error('Board did not reach its interruption mark.');
      },action);
      assert.equal(setup.count,1);
      if(action==='stop'||action==='stop-behind-trim'){assert.equal(await p.locator('#stop-cycle').isEnabled(),true);await p.evaluate(()=>document.getElementById('stop-cycle').click());}
      else if(action==='replace')await p.evaluate(()=>document.getElementById('play-cycle').click());
      else if(action==='reduced')await p.evaluate(()=>{const e=document.getElementById('reduced-motion');e.checked=true;e.dispatchEvent(new Event('change',{bubbles:true}));});
      else if(action==='room')await p.evaluate(()=>document.querySelector('.room-picker [data-room="study"]').click());
      else if(action==='cast')await p.evaluate(()=>document.querySelector('[data-character="nexus"]').click());
      else if(action==='life-off')await p.evaluate(()=>{const el=document.getElementById('office-life');el.checked=false;el.dispatchEvent(new Event('change',{bubbles:true}));});
      else await p.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'));});
      if(action==='cast')await p.waitForFunction(()=>pixelPreview.getMotion().character==='nexus',null,{polling:25});
      if(action==='room')await p.waitForFunction(()=>pixelPreview.getMotion().room==='study',null,{polling:25});
      await p.evaluate(()=>window.__advance(128,16));
      const result=await p.evaluate(()=>{const l=pixelPreview.getLife();return {count:l.deskPops,board:l.scoreboard.phase,shot:l.shot,observation:pixelPreview.getObservation(),
        residue:document.querySelectorAll('[data-celebration="desk-pop"],[data-desk-pop-casing],[data-desk-pop-board],[data-ceiling-impact]').length};});
      assert.deepEqual(result,{count:1,board:'absent',shot:null,observation:null,residue:0},action);clean.push({action,setup,result});
    }finally{await c.close();}
  }
  return clean;
}
async function attachedSourceCut(){
  const {page:p,context:c}=await host.pageFor('current',{controlled:true,viewport:{width:1260,height:900}});
  let release,started;const gate=new Promise(r=>release=r),loading=new Promise(r=>started=r);
  const scope={source:'g6-native-review',run:'source-takeover',worker:'test-worker',queue:'desk'};
  try{
    await p.route('**/observation-source.json',async r=>{started();await gate;
      await r.fulfill({json:{version:2,enabled:true,producer:'g6-native',provenance:'fixture',scope,endpoint:'/g6-current.json'}});
    });
    await p.route('**/g6-current.json',r=>{
      const at=Date.now()-5;
      return r.fulfill({json:{version:2,profile:'agent-visualizer.observation-publication.v1',producer:'g6-native',provenance:'fixture',scope,
        generatedAt:new Date(at).toISOString(),expiresAt:new Date(at+45000).toISOString(),recheckpoint:true,
        packets:[{kind:'snapshot',seq:1,facts:{received:['g6-task'],completed:[],reviews:[],dispatched:[],delivered:[],director:false,continuity:false,
          workerQueue:{queueId:'desk',pending:[]},activity:{phase:'working',item:'g6-task'}}}]}});
    });
    await p.reload({waitUntil:'domcontentloaded'});await loading;
    await p.waitForFunction(()=>!!window.pixelPreview,null,{polling:30});
    const before=await p.evaluate(async()=>{
      for(const [id,set] of [['office-life',true],['idle-motion',false],['auto-rotate',false],['atmosphere-enabled',false]]){
        const el=document.getElementById(id);el.checked=set;el.dispatchEvent(new Event('change',{bubbles:true}));
      }
      await window.__advance(128,16);
      document.getElementById('life-kind').value='desk-pop';document.getElementById('preview-life').click();
      for(let i=0;i<1000;i++){
        await window.__advance(16,16);const l=pixelPreview.getLife();
        if(!l.foreground&&l.scoreboard.phase==='holding')return {board:l.scoreboard,count:l.deskPops,observation:pixelPreview.getObservation()};
      }
      throw Error('The ordinary preview did not reach the standing board before source takeover.');
    });
    assert.equal(before.count,1);assert.equal(before.observation,null);release();
    await p.waitForFunction(()=>pixelPreview.getObservation()?.phase==='working',null,{polling:25,timeout:7500});
    await p.evaluate(()=>window.__advance(128,16));
    const after=await p.evaluate(()=>{const l=pixelPreview.getLife(),o=pixelPreview.getObservation();return {count:l.deskPops,board:l.scoreboard,shot:l.shot,witness:l.lastDeskPop,
      work:{phase:o.phase,item:o.activeItem,director:o.director,continuity:o.continuity},nodes:document.querySelectorAll('[data-desk-pop-board],[data-desk-pop-casing],[data-ceiling-impact]').length};});
    assert.equal(after.count,1);assert.equal(after.board.phase,'absent');assert.equal(after.shot,null);assert.equal(after.witness,null);assert.equal(after.nodes,0);
    assert.deepEqual(after.work,{phase:'working',item:'g6-task',director:false,continuity:false});
    return {before,after};
  }finally{release();await c.close();}
}
try{
  await page.goto(new URL('index.html?studio=1',page.url()).href,{waitUntil:'networkidle'});
  await page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{polling:30});
  for(const [character,room] of pairings)if(!selection.length||selection.includes(character))report.cases.push(await runCase(character,room));
  if(!selection.length){report.normal=await normalLifecycle();report.interruptions=await panelInterruptions();report.attachedSource=await attachedSourceCut();}
  assert.deepEqual(host.errors,[]);report.passed=true;
}finally{
  report.driverSha256=hash(await readFile(fileURLToPath(import.meta.url)));report.sources=host.sources.current;
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');await host.close();
}
