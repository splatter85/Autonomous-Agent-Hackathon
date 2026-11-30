// Windows native Chromium proof. All public bookmarks run forward from one admission.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,readFile,readdir,writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {SMOKE_BOOKMARKS} from '../office-stories.mjs';
import {setup} from './polish-a-review-browser.mjs';

const [directory,...selection]=process.argv.slice(2);
if(!directory)throw new Error('Usage: node qa/polish-g-story-check.mjs EMPTY_OUTPUT [pixel nexus atlas aureus]');
const out=path.resolve(directory);
await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const host=await setup(),hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const report={host:os.hostname(),browser:host.browser.version(),runs:[],errors:host.errors};
const {context,page}=await host.pageFor('current',{controlled:true,viewport:{width:1536,height:865}});
const scratch=await context.newPage();
const step=ms=>page.evaluate(n=>window.__advance(n,16),ms);
async function reach() {
  const result=await page.evaluate(async()=>{
    for(let i=0;i<140;i++){
      const s=visualizerStudio.status();
      if(s.error||s.capture?.reached||!s.running)return s;
      await window.__advance(160,16);
    }
    throw new Error('Capture did not settle');
  });
  assert.ok(!result.error&&result.capture?.reached&&result.story,JSON.stringify({error:result.error,phase:result.phase,story:result.story}));
  return result;
}
async function geometry(){
  return page.evaluate(()=>{
    const stage=document.querySelector('#workstation'),inv=stage.getScreenCTM().inverse();
    function point(el,x=0,y=0){const p=new DOMPoint(x,y).matrixTransform(inv.multiply(el.getScreenCTM()));return {x:p.x,y:p.y};}
    const part=name=>stage.querySelector('[data-office-story-part="'+name+'"]'),anchor=name=>stage.querySelector('[data-story-anchor="'+name+'"]');
    const s=visualizerStudio.status(),rig=pixelPreview.getAttachments(),cig=part('cigarette'),lighter=part('lighter'),tray=part('ashtray');
    const mouth=rig.mouth,cigAt=point(cig),lightAt=point(lighter),filter=point(cig,anchor('filter').x.baseVal.value,0),ember=point(anchor('ember')),flame=point(anchor('flame'),4,-48),well=point(anchor('ash-well'));
    function distance(a,b){return Math.hypot(a.x-b.x,a.y-b.y);}
    const visibility=n=>!!n&&getComputedStyle(n).display!=='none'&&getComputedStyle(n).visibility!=='hidden';
    return {phase:s.phase,clock:s.capture,story:s.story,mouth,flame,ember,well,
      distances:{flame:distance(flame,ember),mouth:distance(filter,mouth),tray:distance(ember,well),rightGrip:distance(cigAt,rig.right.grip),leftGrip:distance(lightAt,rig.left.grip)},
      visible:{tray:visibility(tray),lighter:visibility(lighter),cigarette:visibility(cig),fire:visibility(anchor('flame'))&&visibility(lighter),glow:visibility(anchor('ember').lastElementChild)&&visibility(cig),bell:visibility(part('bell')),caption:visibility(part('caption'))},
      owners:{cigarette:cig.dataset.owner,lighter:lighter.dataset.owner,tray:tray.dataset.owner},caption:part('caption').textContent,
      operationalHeld:Object.keys(pixelPreview.getMotion().held),observation:pixelPreview.getObservation(),busy:pixelPreview.getMotion().busy};
  });
}
async function crop(rect){
  const clip=await page.evaluate(({x,y,width,height})=>{
    const m=document.querySelector('#workstation').getScreenCTM(),a=new DOMPoint(x,y).matrixTransform(m),b=new DOMPoint(x+width,y+height).matrixTransform(m);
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

async function painted(rect,selector,base) {
  const before=base??await crop(rect);
  const hidden=await page.addStyleTag({content:selector+'{visibility:hidden!important}'});
  try{return await compare(before,await crop(rect));}
  finally{await hidden.evaluate(node=>node.remove());}
}
async function eyes(){
  const boxes=await page.evaluate(()=>{
    const n=document.querySelector('[data-cast-part="head"]'),stage=document.querySelector('#workstation');
    const m=stage.getScreenCTM().inverse().multiply(n.getScreenCTM());
    const local=visualizerStudio.status().character==='nexus'?[[465,122],[545,122]]:[[257.5,119],[306.5,117.5]];
    return local.map(([x,y])=>{const p=new DOMPoint(x,y).matrixTransform(m);return {x:p.x-6,y:p.y-5,width:12,height:10};});
  });
  const result=[];
  for(const box of boxes)result.push(await painted(box,'[data-arm="right"],[data-arm="left"],[data-office-story-part="cigarette"]'));
  return result;
}
async function sheet(frames,name){
  const jpeg=await scratch.evaluate(async items=>{
    const imgs=await Promise.all(items.map(async x=>{const img=new Image();img.src='data:image/png;base64,'+x.data;await img.decode();return img;}));
    const w=440,h=270,c=document.createElement('canvas');c.width=2*w;c.height=2*(h+33);const ctx=c.getContext('2d');
    ctx.fillStyle='#182421';ctx.fillRect(0,0,c.width,c.height);ctx.fillStyle='#f8f0dc';ctx.font='16px Arial';
    imgs.forEach((im,i)=>{const x=(i%2)*w,y=Math.floor(i/2)*(h+33),scale=Math.min(w/im.width,h/im.height);
      ctx.fillText(items[i].label,x+9,y+22);ctx.drawImage(im,x+(w-im.width*scale)/2,y+32+(h-im.height*scale)/2,im.width*scale,im.height*scale);});
    return c.toDataURL('image/jpeg',.93).split(',')[1];
  },frames.map(f=>({label:f.label,data:f.bytes.toString('base64')})));
  await writeFile(path.join(out,name),Buffer.from(jpeg,'base64'));
}
async function fixture(character,room){
  const frames=[],rows=[],continuous={flame:[],mouth:[],tray:[]};let generation=null;
  for(const [i,mark] of SMOKE_BOOKMARKS.entries()){
    if(!i)await page.evaluate(({character,room,ms})=>visualizerStudio.run('office.smoke-break',{character,room,speed:1,sound:false,captureAtMs:ms}),{character,room,ms:mark.ms});
    else await page.evaluate(ms=>visualizerStudio.command('capture-next',ms),mark.ms);
    const contacts=await page.evaluate(async()=>{
      const traces={flame:[],mouth:[],tray:[]};
      for(let i=0;i<1450;i++){
        const r=visualizerStudio.status(),s=r.story;
        if(r.error||r.capture?.reached||!r.running)break;
        if(s){
          const t=s.elapsedMs,values=s.contacts;
          if(t>=4420&&t<=4870)traces.flame.push({ms:t,error:values.flameGap});
          if(t>=7240&&t<=7900)traces.mouth.push({ms:t,error:values.mouthGap});
          if(t>=14790&&t<=15120)traces.tray.push({ms:t,error:values.trayGap});
        }
        await window.__advance(16,16);
      }
      return traces;
    });
    for(const k of Object.keys(contacts))continuous[k].push(...contacts[k]);
    const state=await reach(),g=await geometry();g.painted={};rows.push(g);
    generation??=state.generation;
    assert.equal(state.generation,generation);assert.equal(state.capture.elapsedMs,mark.ms);assert.equal(g.story.elapsedMs,mark.ms);
    assert.deepEqual(g.operationalHeld,[]);assert.equal(g.busy,false);assert.equal(g.observation,null);
    assert.deepEqual(g.owners,g.story.owners);
    if(g.owners.cigarette==='right')assert.ok(g.distances.rightGrip<.05,'right hand registration');
    if(g.owners.lighter==='left')assert.ok(g.distances.leftGrip<.05,'left hand registration');
    if(mark.ms===4680){
      assert.ok(g.visible.fire&&g.visible.glow&&g.distances.flame<3);
      const region={x:g.flame.x-112,y:g.flame.y-74,width:240,height:158},bytes=await crop(region);
      for(const [key,selector] of [['flame','[data-story-anchor="flame"]'],['lighter','[data-office-story-part="lighter"]'],['ember','[data-story-anchor="ember"]']])
        g.painted[key]=await painted(region,selector,bytes);
      assert.ok(g.painted.flame>40&&g.painted.lighter>300&&g.painted.ember>10,JSON.stringify(g.painted));
      frames.push({label:'Lighting · '+mark.ms+' ms',bytes});
    }
    if(mark.ms===7580){
      assert.ok(g.story.dragged&&g.visible.glow&&!g.visible.lighter&&g.distances.mouth<3);
      const region={x:g.mouth.x-104,y:g.mouth.y-82,width:235,height:176},bytes=await crop(region);
      g.painted.filter=await painted(region,'[data-story-anchor="filter"]',bytes);
      assert.ok(g.painted.filter>20,JSON.stringify(g.painted));
      if(character==='nexus'||character==='aureus'){g.painted.eyeOcclusion=await eyes();assert.deepEqual(g.painted.eyeOcclusion,[0,0]);}
      frames.push({label:'Drag · '+mark.ms+' ms',bytes});
    }
    if(mark.ms===8620){
      const region={x:g.mouth.x-84,y:g.mouth.y-76,width:147,height:101};
      g.painted.smoke=await painted(region,'[data-office-story-part="smoke"]');assert.ok(g.painted.smoke>=10,JSON.stringify(g.painted));
    }
    if(mark.ms===12200){
      assert.equal(g.caption,'Put it out!');assert.ok(g.visible.bell&&g.visible.caption&&g.story.payoff);
      const region={x:660,y:265,width:524,height:309},bytes=await crop(region);
      g.painted.bell=await painted(region,'[data-office-story-part="bell"]',bytes);
      g.painted.gripper=await painted(region,'[data-boss-grip="pointing"]',bytes);
      g.painted.caption=await painted(region,'[data-office-story-part="caption"]',bytes);
      assert.ok(g.painted.bell>1400&&g.painted.gripper>40&&g.painted.caption>5000,JSON.stringify(g.painted));
      if(character==='atlas'){
        const lens=await page.evaluate(()=>{
          const st=document.querySelector('#workstation'),n=st.querySelector('[data-cast-part="moving-lens"]');
          const m=st.getScreenCTM().inverse().multiply(n.getScreenCTM()),p=new DOMPoint(572,361).matrixTransform(m);
          return {x:p.x-16,y:p.y-16,width:32,height:32};
        });
        g.painted.lensOcclusion=await painted(lens,'[data-arm="right"],[data-arm="left"],[data-office-story-part="cigarette"]');
        assert.equal(g.painted.lensOcclusion,0);
      }
      frames.push({label:'Bell’s reprimand · '+mark.ms+' ms',bytes});
      await page.locator('#workstation').screenshot({path:path.join(out,character+'-wide.jpg'),type:'jpeg',quality:87});
      await page.evaluate(()=>visualizerStudio.command('inspect',{view:'story',solo:true}));
      const snapshot=await page.evaluate(async()=>{const file=await visualizerStudio.capture();return {metadata:file.metadata,bytes:file.blob.size};});
      assert.equal(snapshot.metadata.ownership.story.id,g.story.id);assert.equal(snapshot.metadata.inspection.solo,true);
      assert.equal(snapshot.metadata.phase,g.phase);assert.ok(snapshot.bytes>15000);
      await page.evaluate(()=>visualizerStudio.command('inspect',{view:'scene'}));g.soloCapture=snapshot;
    }
    if(mark.ms===15050){
      assert.ok(g.story.extinguished&&!g.visible.glow&&g.distances.tray<3);
      const region={x:g.well.x-108,y:g.well.y-88,width:222,height:150},bytes=await crop(region);
      g.painted.ash=await painted(region,'[data-story-anchor="ember"]',bytes);
      g.painted.well=await painted(region,'[data-story-anchor="ash-well"]',bytes);
      assert.ok(g.painted.ash>5&&g.painted.well>60,JSON.stringify(g.painted));
      frames.push({label:'Stub meets tray · '+mark.ms+' ms',bytes});
    }
    if(mark.ms===18400){assert.deepEqual(g.owners,{tray:'storage',cigarette:'storage',lighter:'storage'});assert.ok(!g.visible.fire&&!g.visible.cigarette&&!g.visible.tray);}
  }
  await sheet(frames,character+'-contacts.jpg');
  await page.evaluate(()=>visualizerStudio.command('resume'));await step(1800);
  assert.equal(await page.locator('[data-office-story-part]').count(),0);
  for(const [beat,values] of Object.entries(continuous)){
    assert.ok(values.length>=12&&values.every(v=>v.error<3),beat+' '+JSON.stringify(values));
  }
  return {character,room,rows,generation,continuous};
}
try{
  await page.goto(new URL('index.html?studio=1',page.url()).href,{waitUntil:'networkidle'});
  await page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{polling:40});
  for(const [character,room] of [['pixel','bright'],['nexus','study'],['atlas','bright'],['aureus','study']]){
    if(selection.length&&!selection.includes(character))continue;
    report.runs.push(await fixture(character,room));
  }
  for(const action of ['stop','reset','replace','reduced']){
    await page.evaluate(()=>visualizerStudio.run('office.smoke-break',{character:'pixel',room:'bright',sound:false,captureAtMs:4680}));
    await reach();
    if(action==='replace')await page.evaluate(()=>visualizerStudio.run('work.dispatch',{sound:false}));
    else if(action==='reduced')await page.evaluate(()=>{visualizerStudio.command('resume');const control=document.querySelector('#reduced-motion');control.checked=true;control.dispatchEvent(new Event('change',{bubbles:true}));});
    else await page.evaluate(name=>visualizerStudio.command(name),action);
    await step(350);
    assert.equal(await page.locator('[data-office-story-part]').count(),0,action);
    await page.evaluate(()=>visualizerStudio.command('reset'));
  }
  report.cuts=['stop','reset','replace','reduced'];assert.deepEqual(host.errors,[]);report.passed=true;
}finally{
  report.sources=host.sources.current;report.driverSha256=hash(await readFile(fileURLToPath(import.meta.url)));
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');await host.close();
}
console.log('Passed native story captures for '+report.runs.map(r=>r.character).join(', '));
