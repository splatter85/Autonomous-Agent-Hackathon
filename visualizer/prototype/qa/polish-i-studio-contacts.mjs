// Public Studio runs. Raw joint and contact points come from the actual SVG link matrices.
import assert from 'node:assert/strict';
import {mkdir, readdir, writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
const [destination, ...casts] = process.argv.slice(2);
if(!destination)throw Error('Pass an empty destination and optional cast IDs.');
const out=path.resolve(destination);await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const host=await setup(), results=[], errors=[];
function installContactWitness(){
 const point=(n,x=0,y=0)=>{if(!n)return null;const m=n.getScreenCTM();return {x:m.a*x+m.c*y+m.e,y:m.b*x+m.d*y+m.f};};
 const pixel={left:{shoulder:[395,582],elbow:[281,724]},right:{shoulder:[689,582],elbow:[803,724]}};
 window.__readCastContact=()=>{
  const api=pixelPreview,motion=api.getMotion(),s=api.getMusicPerformance(),svg=document.querySelector('#workstation');
  const physical={};
  for(const side of ['left','right']){
   const hand=svg.querySelector('[data-grip-origin="'+side+'"]');
   const grip=point(hand,Number(hand?.dataset.gripX),Number(hand?.dataset.gripY));
   if(motion.character==='pixel'){
    const nodes=['upper-arm','forearm'].map(id=>svg.querySelector('[data-pixel-part="'+side+'-'+id+'"]'));
    physical[side]={shoulder:point(nodes[0],...pixel[side].shoulder),elbow:point(nodes[1],...pixel[side].elbow),
     grip};
   }else{
    const joint=part=>{const c=svg.querySelector('[data-cast-link="'+side+'-'+part+'"] > circle');
     return c?point(c,c.cx.baseVal.value,c.cy.baseVal.value):null;};
    physical[side]={shoulder:joint('upper'),elbow:joint('fore'),grip};
   }
  }
  const hand=motion.held.pen,pen=svg.querySelector('[data-prop="pen"]'),paper=svg.querySelector('[data-prop="active-paper"]');
  const nib=point(pen),paperLocal=paper&&nib?new DOMPoint(nib.x,nib.y).matrixTransform(paper.getScreenCTM().inverse()):null,bb=paper?.getBBox();
  const local=contact=>contact&&paper?new DOMPoint(contact.x,contact.y).matrixTransform(paper.getScreenCTM().inverse()).toJSON():null;
  const sheetGrip=local(physical.left.grip);
  const fingertip=api.getAnchors().leftFingertip;
  const sheetFinger=local(fingertip&&point(svg,fingertip.x,fingertip.y));
  const penContact=hand&&point(pen,hand.point.x,hand.point.y);
  const grip=hand&&physical[hand.side].grip;
  const facts=api.getState();
  const torso=svg.querySelector(motion.character==='pixel'?'[data-pixel-part="torso"]':'[data-cast-part="seated-body"]');
 const chest={pixel:[543,580],nexus:[504,360],atlas:[571,362],aureus:[283,275]}[motion.character];
 const chair=svg.querySelector('[data-pixel-part="chair-seat-back"]');
  return {at:api.getSensory().animationTime,phase:motion.phase,studio:visualizerStudio.status().phase,
   running:visualizerStudio.status().running,physical,torso:point(torso,...chest),seat:point(chair,836,720),worker:s.worker,
   svgRect:svg.getBoundingClientRect().toJSON(),penDown:api.getSensory().penDown,nib,nibLocal:paperLocal?{x:paperLocal.x,y:paperLocal.y}:null,
   sheetGrip,sheetFinger,stroke:paper?.querySelector('[data-stroke-id]')?.getAttribute('data-stroke-id')??null,
   penRotation:motion.props.pen?.rotation??null,
   held:Object.keys(motion.held),penError:penContact&&grip?Math.hypot(penContact.x-grip.x,penContact.y-grip.y):null,
   nibOnSheet:!!(bb&&paperLocal&&paperLocal.x>=bb.x&&paperLocal.y>=bb.y&&paperLocal.x<=bb.x+bb.width&&paperLocal.y<=bb.y+bb.height),
   activeStage:svg.querySelectorAll('[data-music-performance]').length,received:facts.received.length,completed:facts.completed.length};
 };
}
try{
 for(const cast of casts.length?casts:['pixel','nexus','atlas','aureus']){
  const folder=path.join(out,cast);await mkdir(folder);
  const {page,context}=await host.pageFor('current',{controlled:true,entry:'index.html?studio=1',viewport:{width:1536,height:1000}});
  try{
   await page.waitForFunction(()=>visualizerStudio?.status().ready,null,{polling:25});
   await page.evaluate(installContactWitness);
   const evaluations={};
   for(const mode of ['idle','working']){
    await page.evaluate(({cast,mode})=>visualizerStudio.run('dance.worker-'+mode,{character:cast,room:'bright',speed:1,sound:false}),{cast,mode});
    const sequence=[],photos=[];
    const wanted=new Set(['left','right',...(mode==='working'?['nib-0-0-0','nib-0-1-1','nib-0-2-3']:[])]);
    while(wanted.size){
     const chunk=await page.evaluate(async({wanted,mode,cast})=>{
      const rows=[];
      for(let i=0;i<5500;i++){
       await window.__advance(32,16,true);
       const f=window.__readCastContact();rows.push(f);
       const threshold=cast==='aureus'?(mode==='idle'?1.2:.34):(mode==='idle'?3:.88);
       const events=wanted.filter(event=>event===f.stroke||
        (f.worker?.[event+'ShoulderLift']??0)>threshold&&(mode==='idle'||f.held.includes('pen')&&f.phase.startsWith('Writing')));
       if(events.length)return {rows,events};
       if(!f.running&&i>4)throw Error('Timed occurrence ended before '+wanted+' '+mode+': '+f.studio);
      }
      throw Error('No '+wanted+' '+mode+' event before 176 s');
     },{wanted:[...wanted],mode,cast});
     sequence.push(...chunk.rows);
     for(const event of chunk.events){
      wanted.delete(event);
      const file=mode+'-'+event+'.png',bytes=await page.locator('#workstation').screenshot({path:path.join(folder,file),animations:'allow'});
      photos.push({event,file,sha256:createHash('sha256').update(bytes).digest('hex'),frame:chunk.rows.at(-1)});
     }
    }
    const rest=await page.evaluate(async()=>{
     const rows=[];
     for(let i=0;i<5500&&visualizerStudio.status().running;i++){
      await window.__advance(32,16,true);rows.push(window.__readCastContact());
     }
     return rows;
    });sequence.push(...rest);
    await writeFile(path.join(folder,mode+'-samples.json'),JSON.stringify(sequence)+'\n');
    const left=photos.find(photo=>photo.event==='left').frame,right=photos.find(photo=>photo.event==='right').frame;
    const differential=f=>f.physical.left.shoulder.y-f.physical.right.shoulder.y;
    const measured=differential(right)-differential(left);
    const peak=Math.max(...sequence.flatMap(f=>[f.worker?.leftShoulderLift??0,f.worker?.rightShoulderLift??0]));
    const writing=sequence.filter(f=>f.held.includes('pen')&&f.phase.startsWith('Writing')&&(f.worker?.leftShoulderLift>.3||f.worker?.rightShoulderLift>.3));
    const x=sequence.map(f=>f.torso.x);
    const torsoTravel=Math.max(...x)-Math.min(...x);
    let writingStance;
    if(mode==='idle'){
     assert.ok(measured>4, 'No opposing motion of independently projected shoulder bearings: '+measured);
     assert.ok(torsoTravel>(cast==='aureus'?1.4:4), 'No visible lateral chest travel: '+torsoTravel);
     for(const sample of sequence){
      assert.ok(Math.hypot(sample.seat.x-left.seat.x,sample.seat.y-left.seat.y)<.05);
      for(const side of ['left','right'])assert.ok(Math.hypot(sample.physical[side].grip.x-left.physical[side].grip.x,sample.physical[side].grip.y-left.physical[side].grip.y)<.1);
     }
    }else{
     const strokes=sequence.filter(f=>f.penDown&&f.held.includes('pen')&&f.phase.startsWith('Writing'));
     const penRotation=cast==='pixel'?75:140;
     const outward=(f,side)=>(f.physical[side].elbow.x-f.physical[side].shoulder.x)*(side==='left'?-1:1);
     const min = read => Math.min(...strokes.map(read)), max = read => Math.max(...strokes.map(read));
     writingStance={samples:strokes.length,leftElbowOut:min(f=>outward(f,'left')),rightElbowOut:min(f=>outward(f,'right')),
      minSupportClearance:min(f=>f.nib.x-f.physical.left.grip.x),leftGripRange:[min(f=>f.sheetGrip.x),max(f=>f.sheetGrip.x)],
      leftFingertipRange:[min(f=>f.sheetFinger.x),max(f=>f.sheetFinger.x)],
      maxRotationError:max(f=>Math.abs(f.penRotation-penRotation))};
     assert.ok(writingStance.samples>16,JSON.stringify(writingStance));
     assert.ok(writingStance.leftElbowOut>2&&writingStance.rightElbowOut>2,JSON.stringify(writingStance));
     assert.ok(writingStance.minSupportClearance>55&&writingStance.leftGripRange.every(x=>x>-83&&x<-68),JSON.stringify(writingStance));
     assert.ok(writingStance.maxRotationError<.01,JSON.stringify(writingStance));
     assert.ok(writing.length>=4,'Insufficient protected writing samples.');
     assert.ok(writing.every(f=>f.penError!==null&&f.penError<.65),'Pen lost the actual painted hand origin.');
     assert.ok(writing.every(f=>f.penDown===true&&f.nibOnSheet),'A raised working shoulder coincided with a nib outside the sheet or before touchdown.');
     assert.ok(sequence.every(f=>f.penDown||!(f.worker?.leftShoulderLift||f.worker?.rightShoulderLift||f.worker?.torsoSway)),'Working groove began before physical touchdown.');
     assert.ok(sequence.at(-1).completed>=1,'Writing rehearsal failed to complete local work.');
    }
    evaluations[mode]={photos,frames:sequence.length,measuredShoulderDifferential:measured,peak,torsoTravel,writingStance,
     writingFrames:writing.length,peakPenError:writing.length?Math.max(...writing.map(f=>f.penError)):null,
     nibContacts:writing.filter(f=>f.nibOnSheet).length,completed:sequence.at(-1).completed};
    await page.evaluate(()=>visualizerStudio.command('stop'));
   }
   assert.ok(evaluations.working.peak<evaluations.idle.peak*.5);
   results.push({cast,evaluations});console.log(cast,'idle, writing, pen contact and natural completion',evaluations.idle.torsoTravel);
  }catch(error){errors.push({cast,message:error.message});console.error(cast,error.message);}
  finally{await context.close();}
  await writeFile(path.join(out,'receipt.json'),JSON.stringify({results,errors,sources:host.sources.current,
   method:'Exact-stepped public Studio and raster screenshots; raw composed shoulder bearings, hand layers and pen/paper geometry.'},null,2)+'\n');
 }
}finally{await host.close();}
const aureus=results.find(row=>row.cast==='aureus');
if(aureus)for(const row of results.filter(row=>row.cast!=='aureus'))
 assert.ok(aureus.evaluations.idle.torsoTravel<.55*row.evaluations.idle.torsoTravel,'Aureus should sway less than '+row.cast);
if(errors.length)throw Error(errors.length+' Studio rig cases failed.');
