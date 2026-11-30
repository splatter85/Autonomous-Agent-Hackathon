// Independent native gallery for the actually audible Country deck in the ordinary viewer.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,readFile,readdir,writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {setup} from './polish-a-review-browser.mjs';

const [directory,...selection]=process.argv.slice(2);
if(!directory)throw new Error('Usage: node qa/polish-g-wardrobe-review.mjs EMPTY_OUTPUT [pixel nexus atlas aureus]');
const out=path.resolve(directory);await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const hash=buffer=>createHash('sha256').update(buffer).digest('hex');
const host=await setup(),report={host:os.hostname(),browser:host.browser.version(),rows:[]};
const {context,page}=await host.pageFor('current',{controlled:true,viewport:{width:1536,height:865}});
const scratch=await context.newPage();const stage=page.locator('#workstation');
const advance=ms=>page.evaluate(n=>window.__advance(n,16),ms);
async function nativeClip(rect) {
  const clip=await page.evaluate(({x,y,width,height})=>{
    const m=document.querySelector('#workstation').getScreenCTM();
    const a=new DOMPoint(x,y).matrixTransform(m),b=new DOMPoint(x+width,y+height).matrixTransform(m);
    return {x:Math.floor(a.x),y:Math.floor(a.y),width:Math.ceil(b.x)-Math.floor(a.x),height:Math.ceil(b.y)-Math.floor(a.y)};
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
async function sheet(frames,name) {
  const encoded=await scratch.evaluate(async frames=>{
    const images=await Promise.all(frames.map(async f=>{const image=new Image();image.src='data:image/png;base64,'+f.bytes;await image.decode();return image;}));
    const w=480,h=275,c=document.createElement('canvas');c.width=w*images.length;c.height=h+30;const ctx=c.getContext('2d');
    ctx.fillStyle='#182421';ctx.fillRect(0,0,c.width,c.height);ctx.fillStyle='#f7f1de';ctx.font='16px Arial';
    images.forEach((image,i)=>{const scale=Math.min(w/image.width,h/image.height);ctx.fillText(frames[i].label,i*w+8,21);ctx.drawImage(image,i*w+(w-scale*image.width)/2,30+(h-scale*image.height)/2,image.width*scale,image.height*scale);});
    return c.toDataURL('image/jpeg',.91).split(',')[1];
  },frames.map(f=>({label:f.label,bytes:f.bytes.toString('base64')})));
  await writeFile(path.join(out,name+'.jpg'),Buffer.from(encoded,'base64'));
}

function makeWave(seconds=24,tone=120){
  const rate=8000,count=seconds*rate,buffer=Buffer.alloc(44+2*count);
  buffer.write('RIFF');buffer.writeUInt32LE(buffer.length-8,4);buffer.write('WAVEfmt ',8);
  buffer.writeUInt32LE(16,16);buffer.writeUInt16LE(1,20);buffer.writeUInt16LE(1,22);
  buffer.writeUInt32LE(rate,24);buffer.writeUInt32LE(2*rate,28);buffer.writeUInt16LE(2,32);buffer.writeUInt16LE(16,34);
  buffer.write('data',36);buffer.writeUInt32LE(2*count,40);
  for(let i=0;i<count;i++)buffer.writeInt16LE(Math.round(3200*Math.sin(2*Math.PI*tone*i/rate)),44+2*i);
  return buffer;
}
const wave=makeWave(),shortWave=makeWave(9,120),plainWave=makeWave(24,210),track='wardrobe-review';
let transition=false;
async function volume(level){
  await page.evaluate(()=>document.getElementById('music-volume').scrollIntoView({block:'center'}));
  const slider=page.locator('#music-volume');await slider.focus();await slider.press(level?'End':'Home');
  await page.waitForFunction(on=>on?pixelPreview.dj.getAudibleTrack()?.country===true:pixelPreview.dj.getAudibleTrack()===null,level,{polling:30});
  await page.evaluate(()=>document.querySelector('#workstation').scrollIntoView({block:'center'}));
}
async function mark(){
  return page.evaluate(async()=>{
    const character=pixelPreview.getMotion().character,svg=document.querySelector('#workstation'),inv=svg.getScreenCTM().inverse();
    const anchors=pixelPreview.getAttachments(),hat=svg.querySelector('[data-cowboy-hat="'+character+'"]');
    const pt=(node,x=0,y=0)=>{const p=new DOMPoint(x,y).matrixTransform(inv.multiply(node.getScreenCTM()));return {x:p.x,y:p.y};};
    const dist=(p,q)=>Math.hypot(p.x-q.x,p.y-q.y);
    const {cowboyHatSpec}=await import('./cowboy-hats.mjs'),brim=cowboyHatSpec(character).brim;
    const clip=svg.querySelector('[data-hat-dressing="clip"]'),eyes=[];
    if(character==='nexus'||character==='aureus'){
      const face=svg.querySelector('[data-cast-part="head"]');
      for(const [x,y] of character==='nexus'?[[465,122],[545,122]]:[[257.5,119],[306.5,117.5]])eyes.push(pt(face,x,y));
    }else if(character==='pixel'){
      const front=svg.querySelector('[data-part="pixel-head"] image');
      for(const x of [1493,1596])eyes.push(pt(front,x,670));
    }else if(character==='atlas')eyes.push(pt(svg.querySelector('[data-cast-part="moving-lens"]'),572,361));
    const grip=anchors.right.grip,owner=hat?.dataset.wardrobeOwner??null;
    const socket=clip&&pt(clip.querySelector('[data-dressing-part="shaft"]')),fork=clip&&pt(clip.querySelector('[data-dressing-part="fork"]'));
    return {character,state:hat?.dataset.wardrobeState??'absent',owner,eyes,clip:!!clip,clamped:clip?.dataset.clamped=== 'true',
      parent:hat?.parentNode?.getAttribute('data-headwear-mount')??null,partyHats:svg.querySelectorAll('[data-celebration="hat"]').length,
      deck:pixelPreview.dj.getAudibleTrack(),held:pixelPreview.getMotion().held,crown:anchors.crown,
      brimGap:owner==='right'?dist(pt(hat,brim.x,brim.y),fork??grip):null,
      headGap:owner==='head'?dist(pt(hat),anchors.crown):null,handleGap:socket?dist(socket,grip):null,
      pose:pixelPreview.getSensory().renderedPose,observation:pixelPreview.getObservation()};
  });
}
async function eyePixels(mark){
  if(!mark.eyes.length)return [];
  const rects=mark.eyes.map(p=>({x:p.x-6,y:p.y-5,width:12,height:10})),before=[];
  for(const rect of rects)before.push(await nativeClip(rect));
  const hidden=await page.addStyleTag({content:'[data-arm="right"],[data-hat-dressing="clip"],[data-cowboy-hat]{visibility:hidden!important}'});
  try{
    const counts=[];
    for(let i=0;i<rects.length;i++)counts.push(await compare(before[i],await nativeClip(rects[i])));
    return counts;
  }finally{await hidden.evaluate(n=>n.remove());}
}
async function check(actor,room){
  await page.evaluate(async({actor,room})=>{
    const set=(id,v)=>{const el=document.getElementById(id);el.checked=v;el.dispatchEvent(new Event('change',{bubbles:true}));};
    set('auto-rotate',false);set('idle-motion',true);set('office-life',true);set('atmosphere-enabled',false);
    if(pixelPreview.getMotion().room!==room)document.querySelector('[data-room="'+room+'"]').click();
    if(pixelPreview.getMotion().character!==actor)document.querySelector('[data-character="'+actor+'"]').click();
  },{actor,room});
  await page.waitForFunction(({actor,room})=>pixelPreview.getMotion().character===actor&&pixelPreview.getMotion().room===room&&!pixelPreview.getIdle().appearanceLoading,{actor,room},{polling:35});
  await advance(160);const before=await mark(),rows=[],frames=[];assert.equal(before.state,'absent');
  assert.equal(before.deck,null);await volume(1);
  const done=await page.evaluate(async()=>{
    for(let i=0;i<400;i++){
      await window.__advance(16,16);
      if(document.querySelector('[data-wardrobe-state="don"]'))return true;
    }
    return {deck:pixelPreview.dj.getAudibleTrack(),life:pixelPreview.getLife(),idle:pixelPreview.getIdle()};
  });
  assert.equal(done,true,JSON.stringify(done));
  const crop={x:550,y:{pixel:38,nexus:0,atlas:183,aureus:0}[actor],width:514,height:436};
  for(const direction of ['don','doff']){
    if(direction==='doff')await volume(0);
    let elapsed=0;
    for(const t of [384,960,1408,1728,1904,2016,2112,2368,2784,3312]){
      await advance(t-elapsed);elapsed=t;const row=await mark();
      assert.equal(row.partyHats,0);
      assert.deepEqual(row.observation,before.observation);
      if(row.owner==='right'&&(!row.clip||row.clamped))assert.ok(row.brimGap<.25,actor+' brim '+JSON.stringify(row));
      if(row.owner==='head')assert.ok(row.headGap<.15,actor+' crown '+JSON.stringify(row));
      if(row.clip)assert.ok(row.handleGap<.2,actor+' clip '+JSON.stringify(row));
      row.eyePixels=await eyePixels(row);
      if(direction==='don'&&[960,1904,2112,3312].includes(t))
        frames.push({label:actor+' · '+(t/1000).toFixed(2)+' s · '+row.state,bytes:await nativeClip(crop)});
      rows.push({t,direction,...row});
    }
    assert.equal(rows.at(-1).state,direction==='don'?'worn':'absent');
  }
  const eyeMax=Math.max(0,...rows.flatMap(r=>r.eyePixels));
  assert.ok(eyeMax<=2,actor+' eye occlusion '+eyeMax);
  await sheet(frames,actor+'-country');
  return {actor,room,eyeMax,rows};
}
async function freshPixel(){
  await page.evaluate(()=>pixelPreview.dj.setVolume(0));await page.reload({waitUntil:'networkidle'});
  await page.waitForFunction(()=>!!window.pixelPreview,null,{polling:30});
  await page.evaluate(()=>{
    for(const [id,checked] of [['office-life',true],['idle-motion',true],['auto-rotate',false],['atmosphere-enabled',false]]){
      const n=document.getElementById(id);n.checked=checked;n.dispatchEvent(new Event('change',{bubbles:true}));
    }
    if(pixelPreview.getMotion().character!=='pixel')document.querySelector('[data-character="pixel"]').click();
  });
  await page.waitForFunction(()=>pixelPreview.getMotion().character==='pixel'&&!pixelPreview.getIdle().appearanceLoading,null,{polling:30});
  await advance(160);await volume(1);
}
async function until(state,max=400){
  return page.evaluate(async({state,max})=>{
    for(let i=0;i<max;i++){
      await window.__advance(16,16);
      const w=pixelPreview.getWardrobe(),m=pixelPreview.getMotion();
      if(state==='writing'?m.busy&&m.held.pen&&m.phase==='Writing with the nib on the paper':
        state==='settled'?!m.busy&&w.state==='absent':w.state===state)
        return {w,held:m.held,phase:m.phase,busy:m.busy,deck:pixelPreview.dj.getAudibleTrack(),observation:pixelPreview.getObservation()};
    }
    throw new Error('Did not reach '+state+' '+JSON.stringify({wardrobe:pixelPreview.getWardrobe(),motion:pixelPreview.getMotion(),idle:pixelPreview.getIdle()}));
  },{state,max});
}
async function normalCuts(){
  const events=[];
  for(const action of ['stop-don','stop-doff','reduced']){
    await freshPixel();await until('don');await advance(780);
    if(action==='stop-doff'){await until('worn');await volume(0);await until('doff');await advance(1920);}
    const before=await mark();
    if(action==='reduced')await page.evaluate(()=>{const r=document.getElementById('reduced-motion');r.checked=true;r.dispatchEvent(new Event('change',{bubbles:true}));});
    else {
      assert.equal(await page.locator('#stop-cycle').isEnabled(),true);
      await page.evaluate(()=>document.getElementById('stop-cycle').click());
    }
    await advance(560);const after=await mark();
    assert.equal(after.state,'absent');assert.equal(after.clip,false);assert.equal(after.partyHats,0);
    events.push({action,before:before.state,after:after.state,clip:after.clip});
    if(action==='reduced')await page.evaluate(()=>{const r=document.getElementById('reduced-motion');r.checked=false;r.dispatchEvent(new Event('change',{bubbles:true}));});
  }
  transition=true;
  await freshPixel();const worn=await until('worn');assert.equal(worn.deck.country,true);
  await page.evaluate(()=>document.getElementById('play-cycle').click());
  const writing=await until('writing',5000);assert.equal(writing.w.state,'worn');assert.ok(writing.held.pen);
  await page.waitForFunction(()=>pixelPreview.dj.getAudibleTrack()?.trackId==='plain',null,{polling:35,timeout:25000});
  await advance(32);const cut=await mark(),pending=await page.evaluate(()=>pixelPreview.getWardrobe());
  assert.equal(cut.deck.country,false);assert.equal(cut.owner,'head');assert.ok(cut.held.pen);assert.equal(pending.pendingRemoval,true);
  const terminal=await until('settled',6000);
  assert.equal(terminal.w.state,'absent');assert.equal(terminal.held.pen,undefined);
  events.push({action:'actual tagged to untagged while writing',worn,writing,untagged:{track:cut.deck,owner:cut.owner,held:cut.held,pending},terminal});
  return events;
}
async function studioCases(){
  const requests=[];
  const witness=req=>{if(/observation-source|automatic-dj\.config|review\.wav/.test(req.url()))requests.push(req.url());};
  page.on('request',witness);
  await page.addInitScript(()=>{
    const access=window.wardrobeStorageAccess=[];window.wardrobeAudioContexts=0;
    const Audio=window.AudioContext;
    if(Audio)window.AudioContext=new Proxy(Audio,{construct(target,args,newTarget){
      window.wardrobeAudioContexts++;return Reflect.construct(target,args,newTarget);
    }});
    for(const [prototype,names] of [[Storage.prototype,['getItem','setItem','removeItem']],[IDBFactory.prototype,['open','deleteDatabase']]]){
      for(const name of names){const old=prototype[name];prototype[name]=function(...args){access.push(name);return Reflect.apply(old,this,args);};}
    }
  });
  await page.goto(new URL('index.html?studio=1',page.url()).href,{waitUntil:'networkidle'});
  await page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{polling:20});
  const summaries=[];
  for(const actor of selection.length?selection:['pixel','nexus','atlas','aureus']){
    const rows=[];
    for(const [ms,owner] of [[1600,'right'],[2400,'head'],[4600,'head'],[8000,'right'],[9600,null]]){
      if(ms===1600)await page.evaluate(({actor,ms})=>visualizerStudio.run('office.country-hat',{character:actor,room:actor==='nexus'||actor==='aureus'?'study':'bright',sound:true,captureAtMs:ms}),{actor,ms});
      else await page.evaluate(ms=>visualizerStudio.command('capture-next',ms),ms);
      const state=await page.evaluate(async()=>{
        for(let i=0;i<130;i++){
          const s=visualizerStudio.status();
          if(s.error||s.capture?.reached||!s.running)return s;
          await window.__advance(160,16);
        }
      });
      assert.ok(state?.capture?.reached&&!state.error,JSON.stringify(state));
      assert.equal(state.sound,false);assert.equal(state.capture.elapsedMs,ms);assert.equal(state.wardrobe.elapsedMs,ms);assert.equal(state.wardrobe.owner,owner);
      const frame=await mark();assert.equal(frame.owner,owner);assert.equal(frame.deck,null);assert.equal(frame.partyHats,0);
      const row={ms,state:state.wardrobe,phase:state.phase,owner:frame.owner,brimGap:frame.brimGap,headGap:frame.headGap,handleGap:frame.handleGap};
      if(ms===4600){
        await page.evaluate(()=>visualizerStudio.command('inspect',{view:'wardrobe',solo:true}));
        const encoded=await page.evaluate(async()=>{const file=await visualizerStudio.capture();return {metadata:file.metadata,bytes:file.blob.size};});
        assert.equal(encoded.metadata.ownership.wardrobe.owner,'head');assert.equal(encoded.metadata.targetMs,ms);
        assert.equal(encoded.metadata.inspection.solo,true);assert.ok(encoded.bytes>15000);row.capture=encoded;
        await page.evaluate(()=>visualizerStudio.command('inspect',{view:'scene'}));
      }
      rows.push(row);
    }
    await page.evaluate(()=>visualizerStudio.command('resume'));await advance(900);
    assert.equal((await page.evaluate(()=>visualizerStudio.status())).running,false);summaries.push({actor,rows});
  }
  await page.evaluate(()=>visualizerStudio.run('office.country-hat',{character:'pixel',sound:false,captureAtMs:1600}));
  await advance(2300);await page.evaluate(()=>visualizerStudio.command('stop'));
  assert.equal(await page.locator('[data-cowboy-hat],[data-hat-dressing="clip"]').count(),0);
  const storage=await page.evaluate(()=>window.wardrobeStorageAccess);assert.deepEqual(storage,[]);assert.deepEqual(requests,[]);
  const audioContexts=await page.evaluate(()=>window.wardrobeAudioContexts);assert.equal(audioContexts,0);
  page.off('request',witness);return {summaries,storage,requests,audioContexts};
}
try{
  await page.route('**/automatic-dj.config.json',route=>{
    const tracks=[{id:track,label:'Synthetic Country tag',src:'music/review.wav'}];
    if(transition)tracks.push({id:'plain',label:'Synthetic untagged song',src:'music/plain.wav'});
    const ids=tracks.map(t=>t.id);
    return route.fulfill({json:{version:1,tracks,groups:{calm:ids,ramp:ids,high:ids},country:{tracks:[track],during:['calm','ramp','high']}}});
  });
  await page.route('**/music/review.wav',route=>route.fulfill({contentType:'audio/wav',body:transition?shortWave:wave}));
  await page.route('**/music/plain.wav',route=>route.fulfill({contentType:'audio/wav',body:plainWave}));
  await page.reload({waitUntil:'networkidle'});
  await page.waitForFunction(()=>!!window.pixelPreview,null,{polling:25});
  for(const [actor,room] of [['pixel','bright'],['nexus','study'],['atlas','bright'],['aureus','study']]){
    if(!selection.length||selection.includes(actor))report.rows.push(await check(actor,room));
  }
  report.cuts=await normalCuts();report.studio=await studioCases();assert.deepEqual(host.errors,[]);report.passed=true;
}finally{
  report.driverSha256=hash(await readFile(fileURLToPath(import.meta.url)));report.waveSha256=hash(wave);report.sources=host.sources.current;report.errors=host.errors;
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');await host.close();
}
console.log('Native Country deck review completed for '+report.rows.map(x=>x.actor).join(', '));
