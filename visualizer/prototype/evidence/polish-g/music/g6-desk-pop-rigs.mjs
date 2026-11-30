import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {setup} from '../../../qa/polish-a-review-browser.mjs';
const host=await setup(),{context,page}=await host.pageFor('current',{controlled:false,viewport:{width:1536,height:865}});
const report={browser:host.browser.version(),scope:'Production cast and SVG, explicitly sampled scene timestamps',rows:[]};
try{
 const url=new URL('desk-pop-owner-fixture.html',page.url()).href;
 await page.route(url,r=>r.fulfill({contentType:'text/html',body:'<style>body{margin:0}svg{display:block}</style><svg id="stage" width="1536" height="865" viewBox="0 0 1536 865"></svg>'}));await page.goto(url);
 await page.evaluate(async()=>{
  const [{createScene},{stageCharacter,preloadArtwork},{instantiateCastRig},{readWorkerAttachments},{createDeskPopPerformance},{solveContact}]=await Promise.all(
   ['./scene.js','./appearance.js','./cast-rig.js','./worker-attachments.mjs','./desk-pop-shot.mjs','./motion.js'].map(s=>import(s)));
  const svg=document.getElementById('stage'),scene=createScene(svg,{idPrefix:'desk-pop-fixture'});
  const world=n=>svg.getScreenCTM().inverse().multiply(n.getScreenCTM());
  const pos=(n,x=0,y=0)=>{const p=new DOMPoint(x,y).matrixTransform(world(n));return {x:p.x,y:p.y};};
  const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
  window.shoot=async character=>{
   const cast=stageCharacter(character,instantiateCastRig,document,'../assets/');cast.mount(scene);await preloadArtwork([...cast.images]);
   const {rig,head}=cast,base={view:'front',expression:'focused',headBob:0,tilt:0,recline:0,lean:0,shiftX:0};
   const set=p=>{rig.setPose(p);head?.setPose(p);},aNow=()=>readWorkerAttachments(rig,head,character);
   const solve=(side,target,b)=>{const n=rig.solveDecorativeContact?.(side,{angle:0,...target});return n?{...n,pose:{[side+'Contact']:n.contact}}:solveContact(side,target,b);};
   const rows=[];
   try{for(const room of ['bright','study','observatory','conservatory'])for(const variant of [0,1,2]){
    const shots=[],cues=[],retired=[],events=[],id=character+'-'+room+'-'+variant;
    const controller=createDeskPopPerformance({scene,svg,onShot:e=>shots.push(e),onCue:(name,o)=>cues.push({name,id:o.id}),cancelCues:p=>retired.push(p)});
    set(base);const admitted=controller.begin({id,character,room,variant,start:0,preview:true,basePose:base,attachments:aNow(),resolveContact:solve});
    let worstGrip=0,worstCasing=0,peakFlash=0,atShot=null,kick=null,after=null,gap=null,armGrips=[],hitMeasure=null,visibleChip=false;
    if(admitted){for(const t of [0,160,400,800,1300,1800,1850,1900,1937,1978,2040,2150,2250,2410,2740,3000,3450,3700,3999,4000]){
     const f=controller.sample(t);set({...base,...f.pose});const a=aNow();controller.updateContacts(a);controller.updateContacts(a);
     const st=controller.snapshot(),prop=svg.querySelector('[data-celebration="desk-pop"]');if(!st||!prop)continue;
     peakFlash=Math.max(peakFlash,st.flashOpacity);
     const gripError=distance(pos(prop,-2,8),a.right.grip);worstGrip=Math.max(worstGrip,gripError);
     const chip=svg.querySelector('[data-ceiling-impact]');if(chip){visibleChip=true;hitMeasure=distance(pos(chip),st.hit);}
     const casing=svg.querySelector('[data-desk-pop-casing]');if(st.casing?.visible)worstCasing=Math.max(worstCasing,distance(pos(casing),st.casing));
     if(t===1850){atShot={grip:a.right.grip,left:a.left.grip,state:st};if(st.fired)gap=distance(pos(svg.querySelector('[data-desk-pop-muzzle]')),st.origin);}
     if(t===1937){kick={grip:a.right.grip,left:a.left.grip,state:st};}
     if(t===2250){after={grip:a.right.grip,left:a.left.grip};}
     if(t===1850||t===1937||t===2250)armGrips.push([t,+a.right.grip.x.toFixed(3),+a.right.grip.y.toFixed(3)]);
     if(t===1850||t===1978||t===2150)events.push({t,fired:st.fired,flash:st.flashOpacity,impact:st.impact,casing:st.casing});
    }}
    controller.dispose();
    rows.push({character,room,variant,admitted,shots,cues,retired,events,worstGrip,worstCasing,peakFlash,originError:gap,hitError:hitMeasure,
      armGrips,visibleChip,rightKick:kick&&distance(atShot.grip,kick.grip),leftKick:kick&&distance(atShot.left,kick.left),
      recovery:after&&distance(atShot.grip,after.grip),residual:svg.querySelectorAll('[data-celebration="desk-pop"],[data-desk-pop-effects],[data-ceiling-impact]').length});
   }return rows;}finally{cast.destroy();}
  };
 });
 for(const character of ['pixel','nexus','atlas','aureus']){const rows=await page.evaluate(c=>shoot(c),character);report.rows.push(...rows);
  console.log(character,rows.filter(r=>r.admitted).length,'admitted',rows.filter(r=>r.shots.length===1).length,'witnessed',
    'kick',Math.min(...rows.map(r=>r.rightKick??0)),Math.max(...rows.map(r=>r.rightKick??0)));
 }
 for(const r of report.rows){assert.ok(r.admitted,r.character+' '+r.variant+' reach');assert.equal(r.shots.length,1);assert.equal(r.peakFlash,1);
  assert.deepEqual(r.cues.map(x=>x.name),['desk-pop','desk-pop-impact']);assert.equal(r.retired.length,1);
  assert.ok(r.worstGrip<.02&&r.worstCasing<.02&&r.originError<.02&&r.hitError<.02&&r.visibleChip,'actual SVG registration');
  assert.ok(r.rightKick>8&&r.leftKick>6&&r.recovery<1);assert.equal(r.residual,0);
 }
 assert.deepEqual(host.errors,[]);report.complete=true;
}finally{report.errors=host.errors;report.sources=host.sources.current;
 await writeFile(new URL('./g6-desk-pop-rigs.json',import.meta.url),JSON.stringify(report,null,2)+'\n');await context.close();await host.close();}
