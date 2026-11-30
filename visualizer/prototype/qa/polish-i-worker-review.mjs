// Independent seated-music review. The control page suppresses only the
// decorative request. Both pages render the same production work/pose/prop timeline.
import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
const out=path.resolve(process.argv[2]??'evidence/polish-i/worker-review');
await mkdir(out,{recursive:true});
const host=await setup(),rows=[],issues=[];
const ids=['pixel','nexus','atlas','aureus'];
function measure() {
  const svg=document.querySelector('#workstation'),a=pixelPreview,motion=a.getMotion(),anchors=a.getAnchors();
  const project=(x,y)=>{const q=new DOMPoint(x,y).matrixTransform(svg.getScreenCTM());return {x:q.x,y:q.y};};
  const joints=Object.fromEntries(Object.entries(anchors).filter(([k,v])=>/^(left|right)(Shoulder|Elbow|Wrist|Grip)$/.test(k)&&Number.isFinite(v?.x))
    .map(([k,v])=>[k,project(v.x,v.y)]));
  const hands={};
  for(const side of ['left','right']){
    const hand=svg.querySelector('[data-grip-origin="'+side+'"]')??svg.querySelector('[data-pixel-part="'+side+'-hand"]');
    const m=hand?.getScreenCTM();
    if(m)hands[side]=[m.a,m.b,m.c,m.d,m.e,m.f];
  }
  const physical={};
  for(const id of ['pen','paper','note','capsule']){
    const p=motion.props[id];if(p)physical[id]=[p.x,p.y,p.rotation,p.scale];
  }
  const tips={};
  for(const prop of ['pen','active-paper']) {
    const el=svg.querySelector('[data-prop="'+prop+'"]'), m=el?.getScreenCTM();
    if(m)tips[prop]=[m.a,m.b,m.c,m.d,m.e,m.f];
  }
  const pen=svg.querySelector('[data-prop="pen"]'),paper=svg.querySelector('[data-prop="active-paper"]');
  const face=paper?.querySelector('[data-paper-shape="flat"] > path:nth-of-type(2)');
  const nib=pen?new DOMPoint(0,0).matrixTransform(pen.getScreenCTM()):null;
  const touchesFace=!!(face&&nib&&face.isPointInFill(nib.matrixTransform(face.getScreenCTM().inverse())));
  const tip=pen&&paper ? new DOMPoint(0,0).matrixTransform(pen.getScreenCTM()).matrixTransform(paper.getScreenCTM().inverse()) : null;
  return {joints,hands,physical,tips,neck:project(anchors.sceneNeck.x,anchors.sceneNeck.y),penDown:a.getSensory().penDown,tipOnSheet:tip?{x:tip.x,y:tip.y}:null,held:motion.held,phase:motion.phase,time:pixelPreview.getSensory().animationTime,touchesFace,
    performance:pixelPreview.getMusicPerformance(),source:pixelPreview.getObservation(),running:visualizerStudio.status().running};
}
const advance=(page,ms)=>page.evaluate(ms=>__advance(ms,16,true),ms);
async function openCase(page,control,character,kind) {
  if(control) await page.route('**/worker-groove.mjs',r=>r.fulfill({contentType:'text/javascript',
    body:"export {liftShoulderKeepingWrist,linkRotation} from './worker-groove.mjs?original';export const sampleSeatedGroove=()=>({leftShoulderLift:0,rightShoulderLift:0,headBob:0,torsoSway:0});"}));
  await page.reload({waitUntil:'networkidle'});
  await page.waitForFunction(()=>window.visualizerStudio?.status().ready);
  await page.evaluate(({character,kind})=>{
    window.reviewRun=visualizerStudio.run('dance.worker-'+kind,{character,room:'bright',sound:false,speed:1}).catch(e=>{window.reviewError=e.message;});
  },{character,kind});
  await page.waitForFunction(()=>!visualizerStudio.status().phase.startsWith('Loading'),null,{polling:30});
  await page.waitForLoadState('networkidle');
}
async function run(character,kind){
  const options={entry:'index.html?studio=1',controlled:true,seed:.5,viewport:{width:1536,height:1000}};
  const [on,off]=await Promise.all([host.pageFor('current',options),host.pageFor('current',options)]);
  try{
    await Promise.all([openCase(on.page,false,character,kind),openCase(off.page,true,character,kind)]);
    const pages=[on.page,off.page], sides=new Set(),captures=[];
    const pair=()=>Promise.all(pages.map(p=>p.evaluate(measure)));
    const move=ms=>Promise.all(pages.map(p=>advance(p,ms)));
    const gap=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
    let maxWrist=0,maxHandMatrix=0,maxProp=0,maxPaintedProp=0,maxNonlift=0,minOther=Infinity,maxShoulder=0,maxElbow=0,writingFrames=0;
    let maxLinkError=0,maxElbowStep=0,allNibSamplesOnFace=true,previous=null;
    const peakBySide={left:0,right:0},timeline=[];
    const phases=[];
    const start=(await pair())[0].time;
    if(kind==='working')await move(12000);
    for(let step=0;step<(kind==='working'?360:45);step++){
      await move(kind==='working'?125:100);
      const [active,control]=await pair();
      assert.equal(active.phase,control.phase,character+' '+active.phase+' vs '+control.phase);
      assert.deepEqual(active.source,control.source);
      const elapsed=active.time-start;
      const phaseKey=[active.phase,Object.keys(active.held).join(','),active.running].join('|');
      if(phases.at(-1)?.phaseKey!==phaseKey)phases.push({phaseKey,elapsed,studio:await on.page.evaluate(()=>({status:visualizerStudio.status().phase,error:visualizerStudio.status().error,runError:window.reviewError}))});
      const writing=active.phase.startsWith('Writing') && !!active.held.pen;
      if(kind==='working'&&!writing){
        assert.equal(active.performance.worker.leftShoulderLift+active.performance.worker.rightShoulderLift,0);
        assert.equal(active.performance.worker.torsoSway,0);
        if(!active.running&&step>15)break;
        continue;
      }
      if(writing)writingFrames++;
      const w=active.performance.worker;
      const side=w.leftShoulderLift>w.rightShoulderLift?'left':'right', other=side==='left'?'right':'left';
      const lift=w[side+'ShoulderLift'];
      const delta=control.joints[side+'Shoulder'].y-active.joints[side+'Shoulder'].y;
      const elbow=gap(control.joints[side+'Elbow'],active.joints[side+'Elbow']);
      const still=gap(control.joints[other+'Shoulder'],active.joints[other+'Shoulder']);
      const oppositeDelta=control.joints[other+'Shoulder'].y-active.joints[other+'Shoulder'].y;
      // Both Nexus bearings settle together to provide elbow room. Subtraction
      // removes the shared rest, while preserving movement of each real socket.
      const riseAboveRest=delta-oppositeDelta;
      const restDistance=(w.shoulderRestDrop??0);
      for(const limb of ['left','right']){
        const c=control.joints,a=active.joints;
        for(const [from,to] of [['Shoulder','Elbow'],['Elbow','Wrist']]){
          maxLinkError=Math.max(maxLinkError,Math.abs(gap(a[limb+from],a[limb+to])-gap(c[limb+from],c[limb+to])));
        }
      }
      const displacements=Object.fromEntries(['left','right'].map(limb=>[limb,
        {shoulderY:control.joints[limb+'Shoulder'].y-active.joints[limb+'Shoulder'].y,
         elbowX:active.joints[limb+'Elbow'].x-control.joints[limb+'Elbow'].x,elbowY:active.joints[limb+'Elbow'].y-control.joints[limb+'Elbow'].y}]));
      if(previous)for(const limb of ['left','right'])maxElbowStep=Math.max(maxElbowStep,Math.hypot(displacements[limb].elbowX-previous[limb].elbowX,displacements[limb].elbowY-previous[limb].elbowY));
      previous=displacements;
      timeline.push({elapsed,side,lift,restDistance,riseAboveRest,displacements,neckShift:active.neck.x-control.neck.x,
        touchesFace:active.touchesFace,controlOnFace:control.touchesFace,nib:active.tipOnSheet});
      if(writing&&(lift>1e-8||restDistance>1e-8))allNibSamplesOnFace&&=active.touchesFace&&control.touchesFace&&active.penDown&&control.penDown;
      peakBySide[side]=Math.max(peakBySide[side],riseAboveRest);
      maxShoulder=Math.max(maxShoulder,riseAboveRest);maxElbow=Math.max(maxElbow,elbow);maxNonlift=Math.max(maxNonlift,still);
      for(const h of ['left','right']){
        for(const k of ['Wrist','Grip'])maxWrist=Math.max(maxWrist,gap(control.joints[h+k],active.joints[h+k]));
        if(active.hands[h]&&control.hands[h]) maxHandMatrix=Math.max(maxHandMatrix,...active.hands[h].map((v,i)=>Math.abs(v-control.hands[h][i])));
      }
      for(const [id,matrix] of Object.entries(active.tips)){
        maxPaintedProp=Math.max(maxPaintedProp,...matrix.map((x,i)=>Math.abs(x-control.tips[id][i])));
      }
      for(const [id,values] of Object.entries(active.physical)) {
        for(const [i,v] of values.entries())if(Number.isFinite(v))maxProp=Math.max(maxProp,Math.abs(v-control.physical[id][i]));
      }
      const liftThreshold=character==='aureus'?(kind==='working'?.32:1.2):(kind==='working'?.65:2.6);
      if(!sides.has(side)&&lift>liftThreshold){
        sides.add(side);minOther=Math.min(minOther,still);
        const js=active.joints, x=Math.min(js.leftShoulder.x,js.rightShoulder.x,js.leftElbow.x,js.rightElbow.x)-48,
          y=Math.min(js.leftShoulder.y,js.rightShoulder.y)-70;
        const clip={x:Math.floor(x),y:Math.floor(y),width:Math.ceil(Math.max(js.leftShoulder.x,js.rightShoulder.x,js.leftElbow.x,js.rightElbow.x)+48-x),
          height:Math.ceil(Math.max(js.leftGrip.y,js.rightGrip.y,js.leftElbow.y,js.rightElbow.y)+28-y)};
        for(const [i,p] of pages.entries())await p.screenshot({clip,path:path.join(out,character+'-'+kind+'-'+side+'-'+(i?'control':'groove')+'.png')});
        captures.push({side,elapsedMs:elapsed,phase:active.phase,lift,shoulderPixels:riseAboveRest,priorPoseShoulderPixels:delta,elbowPixels:elbow,oppositeVsSourcePixels:still,
          held:Object.keys(active.held),tipOnSheet:active.tipOnSheet,joints:active.joints,physical:active.physical,clip});
      }
      if(sides.size===2 && (kind==='working'?writingFrames>16:step>=15))break;
    }
    let clipFile=null;
    if(captures.length===2){
      const clip=captures[0].clip, images=[];
      for(let frame=0;frame<24;frame++){
        images.push(await on.page.screenshot({clip,type:'jpeg',quality:92}));
        await move(50);
      }
      clipFile=character+'-'+kind+'-sequence.mp4';
      execFileSync('ffmpeg',['-v','error','-y','-framerate','20','-f','image2pipe','-vcodec','mjpeg',
        '-i','pipe:0','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-an','-c:v','libx264','-pix_fmt','yuv420p',
        '-crf','18',path.join(out,clipFile)],{input:Buffer.concat(images),windowsHide:true});
    }
    const row={character,kind,clipFile,phases,writingFrames,timeline,peakBySide,maxLinkError,maxElbowStep,allNibSamplesOnFace,maxWrist,maxHandMatrix,maxProp,maxPaintedProp,maxNonlift,minOther,maxShoulder,maxElbow,captures};
    rows.push(row);console.log(JSON.stringify({character,kind,writingFrames,maxWrist,maxHandMatrix,maxProp,maxNonlift,maxShoulder,maxElbow,sides:[...sides]}));
    await writeFile(path.join(out,'worker-geometry.json'),JSON.stringify({complete:false,rows},null,2)+'\n');
    if(sides.size!==2 || Math.min(...Object.values(peakBySide))<(kind==='working'?.22:.75))issues.push(character+' '+kind+' shoulder peak '+maxShoulder);
    if(maxWrist>=.05||maxHandMatrix>=.05||maxProp>=.05||maxPaintedProp>=.05)issues.push(character+' '+kind+' contact drift');
    if(!timeline.some(f=>f.neckShift<-.15)||!timeline.some(f=>f.neckShift>.15))issues.push(character+' '+kind+' missing lateral torso travel');
    if(maxLinkError>=.08)issues.push(character+' '+kind+' rigid link length changed '+maxLinkError);
    if(!allNibSamplesOnFace)issues.push(character+' '+kind+' nib outside the flat painted sheet');
    await on.page.evaluate(()=>visualizerStudio.command('stop'));await advance(on.page,320);
    const end=await on.page.evaluate(measure);
    assert.equal(end.performance.worker.leftShoulderLift+end.performance.worker.rightShoulderLift,0);
    assert.equal(end.performance.worker.torsoSway,0);
  }finally{await Promise.all([on.context.close(),off.context.close()]);}
}

async function nexusTransition(kind){
  const options={entry:'index.html?studio=1',controlled:true,seed:.5,viewport:{width:1536,height:1000}};
  const [on,off]=await Promise.all([host.pageFor('current',options),host.pageFor('current',options)]);
  try {
    await Promise.all([openCase(on.page,false,'nexus',kind),openCase(off.page,true,'nexus',kind)]);
    const pages=[on.page,off.page],move=ms=>Promise.all(pages.map(p=>advance(p,ms)));
    const samples=[],images=[];
    const sourceStart=(await on.page.evaluate(measure)).time;
    if(kind==='working')await move(15100);
    const bounds=rows.find(r=>r.character==='nexus'&&r.kind===kind).captures[0].clip;
    let previous=null,contactFrames=0;
    for(let i=0;i<(kind==='idle'?169:99);i++){
      const [actual,reference]=await Promise.all(pages.map(p=>p.evaluate(measure)));
      const worker=actual.performance.worker;
      const entered=(worker.shoulderRestDrop??0)>1e-6;
      const shoulders={},elbows={};
      for(const side of ['left','right']){
        const shoulder=side+'Shoulder',elbow=side+'Elbow';
        shoulders[side]=actual.joints[shoulder].y-reference.joints[shoulder].y;
        elbows[side]={x:actual.joints[elbow].x-reference.joints[elbow].x,y:actual.joints[elbow].y-reference.joints[elbow].y};
      }
      if(kind==='working'&&entered){
        contactFrames++;
        if(!actual.touchesFace||!reference.touchesFace||!actual.penDown||!reference.penDown)issues.push('Nexus visible entrance/release groove while nib is off sheet at '+(actual.time-sourceStart));
      }
      const elbowStep=previous?Math.max(...['left','right'].map(side=>Math.hypot(elbows[side].x-previous[side].x,elbows[side].y-previous[side].y))):0;
      previous=elbows;
      samples.push({elapsedMs:actual.time-sourceStart,phase:actual.phase,entered,rest:worker.shoulderRestDrop??0,
        shoulders,elbows,elbowStep,penDown:actual.penDown,tipOnSheet:actual.touchesFace});
      images.push(await on.page.screenshot({clip:bounds,type:'jpeg',quality:92}));
      await move(50);
    }
    const file='nexus-'+kind+'-transition.mp4';
    execFileSync('ffmpeg',['-v','error','-y','-framerate','20','-f','image2pipe','-vcodec','mjpeg','-i','pipe:0',
      '-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-an','-c:v','libx264','-pix_fmt','yuv420p','-crf','18',path.join(out,file)],
      {input:Buffer.concat(images),windowsHide:true});
    const entered=samples.filter(s=>s.entered);
    if(!entered.length||samples[0].entered||samples.at(-1).entered)issues.push('Nexus '+kind+' transition incomplete');
    return {kind,file,contactFrames,firstActiveMs:entered[0]?.elapsedMs,lastActiveMs:entered.at(-1)?.elapsedMs,samples};
  }finally{await Promise.all([on.context.close(),off.context.close()]);}
}

try{
  for(const k of (process.env.REVIEW_KIND?[process.env.REVIEW_KIND]:['idle','working']))for(const c of (process.env.REVIEW_CAST?[process.env.REVIEW_CAST]:ids))await run(c,k);
  const transitions=[];
  for(const k of ['idle','working'])if(rows.some(r=>r.character==='nexus'&&r.kind===k))transitions.push(await nexusTransition(k));
  assert.deepEqual(host.errors,[]);
  await writeFile(path.join(out,'worker-geometry.json'),JSON.stringify({complete:!issues.length,issues,browser:host.browser.version(),control:'Same production rig and timeline. Isolated control page returns zero only for the additive groove.',rows,transitions,sources:host.sources.current},null,2)+'\n');
  assert.deepEqual(issues,[]);
}finally{await host.close();}
