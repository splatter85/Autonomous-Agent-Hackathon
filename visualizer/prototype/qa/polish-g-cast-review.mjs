// Independent native review of permanent coffee equipment and party-hat attachment.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,readFile,readdir,writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {setup} from './polish-a-review-browser.mjs';

const [mode,directory]=process.argv.slice(2);
if(!['coffee','hat','rig'].includes(mode)||!directory)throw new Error('Usage: node qa/polish-g-cast-review.mjs coffee|hat|rig EMPTY_OUTPUT');
const out=path.resolve(directory);await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const hash=buffer=>createHash('sha256').update(buffer).digest('hex');
const host=await setup(),report={mode,host:os.hostname(),browser:host.browser.version(),rows:[]};
const {context,page}=await host.pageFor('current',{controlled:true,viewport:{width:1536,height:865},entry:'index.html?studio=1'});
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
async function coffee(room) {
  await page.evaluate(room=>visualizerStudio.run('pose.preset-rest',{room,character:'pixel',sound:false}),room);
  const copier={x:496,y:463,width:95,height:83};
  const before=await nativeClip(copier);
  assert.equal(await page.evaluate(()=>{const n=document.querySelector('[data-office-prop="copier"]');window.permanentCopier??=n;return !!n&&n===window.permanentCopier;}),true);
  await page.evaluate(()=>{
    const machine=document.querySelector('[data-office-prop="copier"]');
    const rows=[];window.coffeeReview={machine,rows,same:true};
    function observe(){
      const state=window.coffeeReview;
      if(!state)return;
      state.same&&=state.machine===document.querySelector('[data-office-prop="copier"]');
      const actors=Array.from(document.querySelectorAll('[data-colleague]'));
      if(actors.length)rows.push(actors.map((n,i)=>{
        const m=n.transform.baseVal.consolidate().matrix,b=n.getBBox();
        const hand=n.querySelector('[data-colleague-grip="'+(i?'left':'right')+'"]');
        const wrist=new DOMPoint(0,0).matrixTransform(n.getScreenCTM().inverse().multiply(hand.getScreenCTM()));
        return {x:m.e,left:m.e+b.x*m.a,right:m.e+(b.x+b.width)*m.a,hand:{x:wrist.x*m.a,y:wrist.y*m.d}};
      }));
      requestAnimationFrame(observe);
    }
    requestAnimationFrame(observe);
  });
  await page.evaluate(room=>visualizerStudio.run('office.coffee',{room,character:'pixel',sound:false,speed:1}),room);
  await advance(32);const first=await nativeClip(copier);
  const frames=[],contacts=[];let ms=32;
  for(const [t,label] of [[3040,'Arriving'],[7696,'First sip'],[12704,'Second sip'],[20368,'Leaving']]){
    await advance(t-ms);ms=t;frames.push({label:room+' · '+label,bytes:await nativeClip({x:192,y:360,width:678,height:265})});
    if(label.endsWith('sip'))contacts.push(await page.evaluate(index=>{
      const actors=[...document.querySelectorAll('[data-colleague]')];
      const pads=[...document.querySelectorAll('[data-copier-pad]')];
      const inv=document.querySelector('#workstation').getScreenCTM().inverse();
      const at=(n,x,y)=>new DOMPoint(x,y).matrixTransform(inv.multiply(n.getScreenCTM()));
      const dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
      const grips=actors.map((a,i)=>dist(at(a.querySelector('[data-colleague-grip="'+(i?'left':'right')+'"]'),0,0),at(pads[i],pads[i].cx.baseVal.value,pads[i].cy.baseVal.value)));
      const actor=actors[index],rim=actor.querySelector('[data-colleague-cup][display="inline"] ellipse');
      const mouth=[...actor.querySelector('[data-colleague-head]').querySelectorAll('path')].at(-1);
      const edge=Array.from({length:25},(_,i)=>{const p=mouth.getPointAtLength(mouth.getTotalLength()*i/24);return at(mouth,p.x,p.y);});
      let gap=Infinity;
      for(let i=0;i<48;i++){const a=i*Math.PI/24,p=at(rim,rim.cx.baseVal.value+rim.rx.baseVal.value*Math.cos(a),rim.cy.baseVal.value+rim.ry.baseVal.value*Math.sin(a));gap=Math.min(gap,...edge.map(q=>dist(p,q)));}
      return {design:actor.dataset.colleague,grips,mouthGap:gap};
    },label==='First sip'?0:1));
  }
  await advance(23600-ms);
  const last=await nativeClip(copier);
  const metrics=await page.evaluate(()=>{
    const {same,rows}=window.coffeeReview;delete window.coffeeReview;
    const peak=rows.slice(1).reduce((v,row,i)=>Math.max(v,...row.map((p,j)=>Math.abs(p.x-rows[i][j].x))),0);
    const reachWindows=[[3450,4560],[18000,19300]].map(([start,end])=>[0,1].map(actor=>{
      let peakStep=0,distance=0;
      for(let frame=Math.ceil(start/16);frame<=Math.floor(end/16);frame++){
        const a=rows[frame-1][actor].hand,b=rows[frame][actor].hand;
        const d=Math.hypot(b.x-a.x,b.y-a.y);peakStep=Math.max(peakStep,d);distance+=d;
      }
      return {peakStep,distance};
    }));
    return {same,frames:rows.length,first:rows[0],last:rows.at(-1),peak,reachWindows,active:pixelPreview.getLife().background,
      remaining:document.querySelectorAll('[data-colleague]').length};
  });
  assert.equal(metrics.same,true);assert.equal(metrics.active,null);assert.equal(metrics.remaining,0);
  assert.ok(metrics.frames>1400&&metrics.peak<10);
  assert.ok(metrics.reachWindows.flat().every(w=>w.peakStep<3&&w.distance>35),'copier contact must travel continuously through both transitions');
  for(const ends of [metrics.first,metrics.last])assert.ok(ends[0].right<0&&ends[1].left>1536,'actors clipped before removal');
  const initialChanged=await compare(before,first),finalChanged=await compare(before,last);
  assert.equal(initialChanged,0);assert.equal(finalChanged,0);
  assert.ok(contacts.every(s=>s.mouthGap<.3&&s.grips.every(g=>g<.09)));
  await page.evaluate(()=>visualizerStudio.command('stop'));
  await page.evaluate(()=>visualizerStudio.run('office.passer-rolling',{character:'atlas',sound:false}));
  await advance(32);
  await page.locator('#office-life').evaluate(el=>{el.checked=false;el.dispatchEvent(new Event('change',{bubbles:true}));});
  await advance(32);
  const restored=await page.evaluate(()=>document.querySelector('[data-office-prop="copier"]')===window.permanentCopier&&
    !document.querySelector('[data-colleague]')&&!document.querySelector('#office-life').checked);
  assert.equal(restored,true);
  await sheet(frames,'coffee-'+room);return {room,...metrics,initialChanged,finalChanged,contacts,restored};
}
async function checkRig(character) {
  const result=await page.evaluate(async character=>{
    const {stageCharacter}=await import('./appearance.js');
    const {instantiateCastRig}=await import('./cast-rig.js');
    const staged=stageCharacter(character,instantiateCastRig,document,'../assets/');
    const rig=staged.rig;
    try {
      const work={leftGrip:'sheet',rightGrip:'pen',writingElbowRoom:1};
      rig.setPose(work);
      const ordinary=rig.getAnchors();
      rig.setPose({...work,leftShoulderLift:7,rightShoulderLift:-5});
      const lifted=rig.getAnchors();
      const branch=[];
      if(rig.solveDecorativeContact){
        const target={x:ordinary.rightShoulder.x+40,y:ordinary.rightShoulder.y+95,angle:0};
        for(const side of [-1,1]){
          rig.setPose({rightGrip:'pistol',rightContact:target,rightPistolBranch:side});
          const current=rig.getAnchors();
          branch.push({elbow:current.rightElbow,grip:current.rightGrip,target});
        }
      }
      rig.setPose(work);
      return {ordinary,lifted,branch,restored:rig.getAnchors()};
    }finally{staged.destroy();}
  },character);
  const gap=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
  for(const arm of ['left','right']){
    for(const joint of ['Wrist','Elbow','Grip']){
      const p=result.ordinary[arm+joint];
      assert.ok(Number.isFinite(p.x)&&Number.isFinite(p.y),character+' '+arm+joint);
    }
    for(const joint of ['Wrist','Grip']){
      const key=arm+joint;
      assert.ok(gap(result.ordinary[key],result.lifted[key])<1e-6,character+' lifted '+key);
      assert.ok(gap(result.ordinary[key],result.restored[key])<1e-6,character+' restored '+key);
    }
  }
  if(result.branch.length){
    for(const value of result.branch)assert.ok(gap(value.grip,value.target)<1e-6,character+' decorative contact');
    assert.ok(gap(result.branch[0].elbow,result.branch[1].elbow)>1,character+' elbow branch');
  }
  return {character,decorativeBranches:result.branch.length};
}

async function hat(character,room) {
  await page.evaluate(({character,room})=>visualizerStudio.run('office.hat',{character,room,sound:false,speed:1}),{character,room});
  const frames=[],rows=[];let ms=0;
  for(const t of [1728,2000,2400,2560,2736,2944,3136,3360,4192,5344,5520,5696,5840,6016,6624,7600]){
    await advance(t-ms);ms=t;
    const mark=await page.evaluate(()=>{
      const stage=document.querySelector('#workstation'),inv=stage.getScreenCTM().inverse();
      const at=(n,x=0,y=0)=>{const p=new DOMPoint(x,y).matrixTransform(inv.multiply(n.getScreenCTM()));return {x:p.x,y:p.y};};
      const prop=stage.querySelector('[data-celebration="hat"]'),tool=stage.querySelector('[data-hat-dressing="clip"]');
      const face=stage.querySelector('[data-cast-part="head"]'),own=prop?.getAttribute('data-hand-owned');
      const anchors=pixelPreview.getAnchors();
      return {owner:own,hat:prop&&at(prop),brim:prop&&at(prop,34,0),grip:anchors.rightGrip,
        clip:tool?.getAttribute('display')==='inline',clamped:tool?.getAttribute('data-clamped')==='true',
        handle:tool&&at(tool.querySelector('[data-dressing-part="shaft"]')),fork:tool&&at(tool.querySelector('[data-dressing-part="fork"]')),
        eyes:face?[at(face,465,122),at(face,545,122)]:[]};
    });
    if(character==='nexus'){
      const rects=mark.eyes.map(p=>({x:p.x-6,y:p.y-5,width:12,height:10}));
      const original=[];for(const rect of rects)original.push(await nativeClip(rect));
      const hide=await page.addStyleTag({content:'[data-cast="nexus"] [data-arm="right"],[data-celebration="hat"]{visibility:hidden!important}'});
      try{mark.eyeDifference=[];for(let i=0;i<rects.length;i++)mark.eyeDifference.push(await compare(original[i],await nativeClip(rects[i])));}
      finally{await hide.evaluate(n=>n.remove());}
    }
    if([1728,2560,4192,6624].includes(t))frames.push({label:character+' · '+(t/1000).toFixed(2)+' s',bytes:await nativeClip({x:560,y:{pixel:90,nexus:12,atlas:220,aureus:48}[character],width:505,height:370})});
    rows.push({t,...mark});
  }
  const worn=rows.find(r=>r.t===4192);assert.equal(worn.owner,'head');
  if(character==='pixel'){
    assert.equal(worn.clip,false);let registrations=0;
    for(const s of rows.filter(r=>r.clip)){
      assert.ok(Math.hypot(s.handle.x-s.grip.x,s.handle.y-s.grip.y)<.15,'clip handle lost grip');
      if(s.clamped&&s.owner!=='head'){registrations++;assert.ok(Math.hypot(s.fork.x-s.brim.x,s.fork.y-s.brim.y)<.15,'fork lost brim');}
    }
    assert.ok(registrations>=3);
  }else{
    if(character==='nexus')assert.ok(rows.every(r=>r.eyeDifference?.length===2&&r.eyeDifference.every(n=>n<=2)),'eye occlusion');
    for(const r of rows.filter(r=>r.owner==='right'))assert.ok(Math.hypot(r.brim.x-r.grip.x,r.brim.y-r.grip.y)<.15,'hand/brim continuity');
  }
  await advance(1040);assert.equal(await page.locator('[data-celebration="hat"]').count(),0);
  await page.evaluate(({character,room})=>visualizerStudio.run('office.hat',{character,room,sound:false,speed:1}),{character,room});
  await advance(3232);assert.equal(await page.locator('[data-celebration="hat"]').count(),1);
  await page.evaluate(()=>visualizerStudio.command('stop'));
  assert.equal(await page.locator('[data-hat-dressing="clip"],[data-celebration="hat"]').count(),0);
  await sheet(frames,'party-hat-'+character);return {character,room,rows};
}
try{
  await page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{polling:40});
  assert.equal(await stage.getAttribute('viewBox'),'0 0 1536 865');
  if(mode==='rig'){for(const character of ['nexus','atlas','aureus'])report.rows.push(await checkRig(character));}
  else if(mode==='coffee'){for(const room of ['bright','study'])report.rows.push(await coffee(room));}
  else {for(const [actor,room] of [['pixel','bright'],['nexus','study'],['atlas','bright'],['aureus','study']])report.rows.push(await hat(actor,room));}
  assert.deepEqual(host.errors,[]);report.passed=true;
}finally{
  report.driverSha256=hash(await readFile(fileURLToPath(import.meta.url)));report.sources=host.sources.current;report.errors=host.errors;
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');await host.close();
}
console.log('PASS independent '+mode+' review on Windows.');
