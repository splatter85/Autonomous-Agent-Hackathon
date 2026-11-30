// Independent irregular PCM accents with treble-only windows. Native RAF and AudioContext time.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {openMusicFixture} from '../../../../qa/polish-f-music-check.mjs';
import {setup} from '../../../../qa/polish-a-review-browser.mjs';

const out=path.resolve(process.argv[2]??fileURLToPath(new URL('.',import.meta.url)));
await mkdir(out,{recursive:true});
const sha=b=>createHash('sha256').update(b).digest('hex');
const rate=22050,seconds=48,cycle=4.8,onsets=[];
for(let bar=0;bar<seconds;bar+=cycle)for(const beat of [.31,.89,1.28,1.97,2.49])onsets.push(bar+beat);
const pcm=Buffer.alloc(44+seconds*rate*2);
pcm.write('RIFF');pcm.writeUInt32LE(pcm.length-8,4);pcm.write('WAVEfmt ',8);pcm.writeUInt32LE(16,16);
pcm.writeUInt16LE(1,20);pcm.writeUInt16LE(1,22);pcm.writeUInt32LE(rate,24);pcm.writeUInt32LE(rate*2,28);pcm.writeUInt16LE(2,32);pcm.writeUInt16LE(16,34);pcm.write('data',36);pcm.writeUInt32LE(pcm.length-44,40);
let n=0;
for(let i=0;i<seconds*rate;i++){
  const t=i/rate;while(n+1<onsets.length&&onsets[n+1]<=t)n++;
  const age=t-onsets[n],bass=age<0?0:.66*Math.min(1,age/.008)*Math.exp(-age*17)*Math.sin(2*Math.PI*92*age);
  const hi=t%.36,treble=.38*Math.min(1,hi/.004)*Math.exp(-hi*22)*Math.sin(2*Math.PI*1870*t);
  pcm.writeInt16LE(Math.round(32767*(bass+treble)),44+i*2);
}
const host=await setup(),report={pcmSHA256:sha(pcm),pcmHz:rate,seconds,cycle,onsets,rows:[],speaker:'Chromium muted',errors:[]};
async function scene(character,phase){
  const {page,context}=await openMusicFixture(host,{character,phase,kind:'bass'});
  let loads=0;
  await page.route('**/music/f-proof.wav',route=>{loads++;return route.fulfill({contentType:'audio/wav',body:pcm});});
  await page.reload({waitUntil:'networkidle'});
  if(phase!=='demo-work')await page.waitForFunction(p=>pixelPreview.getObservation()?.phase===p,phase);
  await page.evaluate(c=>{
    for(const [id,value] of [['auto-rotate',false],['idle-motion',true],['working-personality',true],['atmosphere-enabled',false]]){
      const e=document.getElementById(id);e.checked=value;e.dispatchEvent(new Event('change'));
    }
    if(pixelPreview.getMotion().character!==c)document.querySelector('[data-character="'+c+'"]').click();
  },character);
  await page.waitForFunction(c=>pixelPreview.getMotion().character===c,character);
  const volume=page.locator('#music-volume');await volume.focus();await volume.press('Home');await volume.press('End');
  await page.waitForFunction(()=>pixelPreview.dj.getState().status==='playing'&&window.musicFixtureDeck);
  assert.equal(await page.evaluate(()=>pixelPreview.dj.getBeatPhase()),null);
  assert.ok(loads>0);return {page,context};
}
async function sample(page,duration,keepStills){
  return page.evaluate(({duration,keepStills})=>new Promise(resolve=>{
    const rows=[],stills={},start=performance.now(),api=pixelPreview;
    const atlas=api.getMotion().character==='atlas';
    const target=document.querySelector(atlas?'[data-cast-part="moving-lens"]':'[data-part="pixel-head"]');
    const support=atlas?target.parentNode.parentNode:target.parentNode;
    function frame(){
      const deck=window.musicFixtureDeck,time=deck.context.currentTime-deck.at+deck.offset;
      const motion=api.getMotion(),pose=api.getSensory().renderedPose,bob=pose.headBob??0;
      const sm=support.getCTM(),am=target.getCTM();const anchor=api.getAnchors(),h=motion.held.pen,p=motion.props.pen;
      let gripError=null;
      if(h&&p){const grip=anchor[h.side+'Grip'],a=p.rotation*Math.PI/180;
        gripError=Math.hypot(p.x+p.scale*(Math.cos(a)*h.point.x-Math.sin(a)*h.point.y)-grip.x,p.y+p.scale*(Math.sin(a)*h.point.x+Math.cos(a)*h.point.y)-grip.y);}
      rows.push({time,bob,phase:motion.phase,view:pose.view,gripError,transform:target.getAttribute('transform'),shellMatrix:[sm.a,sm.b,sm.c,sm.d,sm.e,sm.f],nodeY:am.f});
      const key=bob>.44?'dip':bob===0?'rest':null;
      if(keepStills&&key&&!stills[key]&&(atlas||motion.phase==='Writing with the nib on the paper')){
        const original=document.querySelector('#workstation'),copy=original.cloneNode(true);
        copy.setAttribute('viewBox',atlas?'495 315 525 294':'510 215 540 345');
        copy.setAttribute('width','530');copy.setAttribute('height','314');
        stills[key]={time,bob,markup:copy.outerHTML};
      }
      if(performance.now()-start<duration)requestAnimationFrame(frame);else resolve({rows,stills,base:document.baseURI});
    }
    requestAnimationFrame(frame);
  }),{duration,keepStills});
}
async function film(result,file){
  const sheet=await host.browser.newPage({viewport:{width:1080,height:351}});
  try{
    await sheet.setContent('<body style="display:flex;margin:0;background:#162324;color:#fff;font:15px Arial"></body>');
    await sheet.evaluate(({stills,base})=>{
      for(const key of ['rest','dip']){
        const still=stills[key];if(!still)continue;
        const frame=document.createElement('iframe');frame.style='width:540px;height:350px;border:0';
        frame.srcdoc='<base href="'+base+'"><body style="margin:0;background:#162324;color:#fff;font:15px Arial"><p style="margin:5px">'+key+' · '+still.time.toFixed(3)+' s</p>'+still.markup+'</body>';document.body.append(frame);
      }
    },{stills:result.stills,base:result.base});
    await sheet.waitForLoadState('networkidle');await sheet.screenshot({path:path.join(out,file),type:'jpeg',quality:92});
  }finally{await sheet.close();}
}
try{
  for(const [character,phase] of [['atlas','working'],['pixel','demo-work']].filter(([c])=>!process.argv[3]||c===process.argv[3])){
    const {context,page}=await scene(character,phase);
    try{
      if(phase==='demo-work'){
        await page.locator('#animation-lab > summary').click();await page.evaluate(()=>{document.getElementById('long-work').checked=true;document.getElementById('play-cycle').click();});
        await page.waitForFunction(()=>pixelPreview.getMotion().phase==='Writing with the nib on the paper',null,{timeout:65000});
      }
      const evidence=await sample(page,5500,true),rows=evidence.rows;
      const peaks=rows.filter((r,i)=>i>0&&i<rows.length-1&&r.bob>.18&&r.bob>=rows[i-1].bob&&r.bob>rows[i+1].bob).map(r=>{
        const hit=onsets.findLast(t=>t<=r.time);return {time:r.time,bob:r.bob,lagMs:Math.round((r.time-hit)*1000),transform:r.transform};
      });
      const silence=rows.filter(r=>r.time%cycle>2.92&&r.time%cycle<4.69);
      const moving=rows.filter(r=>r.bob>.04);
      assert.ok(peaks.length>=2);assert.ok(peaks.every(p=>p.lagMs>=0&&p.lagMs<230));
      assert.ok(silence.length>50&&silence.every(r=>r.bob===0),'treble-only gap moved the head');
      assert.ok(moving.every(r=>r.view==='working'&&r.bob<=.65));
      const shellVariants=new Set(rows.map(r=>r.shellMatrix.join(','))).size;
      if(character==='atlas')assert.equal(shellVariants,1,'Atlas shell moved');
      else {
        const bad=moving.filter(r=>r.phase!=='Writing with the nib on the paper'||r.gripError===null||r.gripError>=.01);
        if(bad.length)report.badWritingFrames=bad;
        assert.equal(bad.length,0,JSON.stringify(bad));
      }
      await film(evidence,character+'-native-frames.jpg');
      const summary={character,phase,nativeFrames:rows.length,pulsePeaks:peaks,gapFrames:silence.length,
        shellVariants,headTransforms:new Set(rows.map(r=>r.transform)).size,nibGripMax:character==='pixel'?Math.max(...moving.map(r=>r.gripError)):null,
        stills:Object.fromEntries(Object.entries(evidence.stills).map(([k,v])=>[k,{time:v.time,bob:v.bob}]))};
      if(character==='atlas'){
        await page.emulateMedia({reducedMotion:'reduce'});const hidden=await sample(page,1100,false);assert.ok(hidden.rows.every(r=>r.bob===0));summary.reducedFrames=hidden.rows.length;
      }else{
        await page.locator('#stop-cycle').click();const stopped=await sample(page,650,false);assert.ok(stopped.rows.every(r=>r.bob===0));summary.stoppedFrames=stopped.rows.length;
      }
      report.rows.push(summary);console.log(character,peaks.length,'native onset peaks');
    }finally{await context.close();}
  }
  report.errors=host.errors;assert.deepEqual(report.errors,[]);report.passed=true;
}finally{
  report.served=host.sources.current;report.driverSHA256=sha(await readFile(fileURLToPath(import.meta.url)));
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');await host.close();
}
