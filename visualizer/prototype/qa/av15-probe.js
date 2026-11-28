// Loaded only by the qualification driver, after the actual page is ready.
import {cueCoverage,currentTimingVersion,expectedCounts as expected,timingCoverage} from './av15-coverage.js';
export {cueCoverage};
const $=s=>document.querySelector(s);
const app=()=>window.pixelPreview;
const wait=t=>new Promise(r=>setTimeout(r,t));
const names={paper:'active-paper',note:'review-note',pen:'pen',cap:'capsule-cap',capsule:'capsule'};

export async function select({robot,room,outcome,reduced}){
  $('#reset-preview').click();
  $('#idle-motion').checked=false;
  $('#idle-motion').dispatchEvent(new Event('change'));
  const motion=$('#reduced-motion');
  if(motion.checked!==reduced){motion.checked=reduced;motion.dispatchEvent(new Event('change'));}
  if(app().getMotion().character!==robot)$('[data-character="'+robot+'"]').click();
  if(app().getMotion().room!==room)$('[data-room="'+room+'"]').click();
  for(let i=0;i<200;i++){
    const m=app().getMotion();
    if(m.character===robot&&m.room===room)break;
    await wait(20);
  }
  const m=app().getMotion();
  if(m.character!==robot||m.room!==room)throw new Error('Appearance did not select');
  $('#outcome').value=outcome;
}

function renderedContact(element, side, point) {
  const finger=element.parentElement?.parentElement?.querySelector('[data-grip-origin="'+side+'"]');
  const grip=finger?.getScreenCTM(), prop=element.getScreenCTM();
  if(!grip||!prop||!finger.getClientRects().length)throw Error('Missing rendered '+side+' finger landmark');
  const a=new DOMPoint(Number(finger.dataset.gripX),Number(finger.dataset.gripY)).matrixTransform(grip);
  const b=new DOMPoint(point.x,point.y).matrixTransform(prop);
  const error=Math.hypot(a.x-b.x,a.y-b.y);
  if(!Number.isFinite(error))throw Error('Invalid rendered '+side+' hand contact');
  return error;
}

export async function probeContactControl(){
  const config={robot:'pixel',room:'bright',outcome:'local',reduced:false};
  await select(config);
  const host=app(), paper=$('[data-prop="active-paper"]');
  $('#play-cycle').click();
  try{
    const deadline=performance.now()+30000;
    while(performance.now()<deadline){
      await new Promise(requestAnimationFrame);
      const hand=host.getMotion().held.paper;
      if(!hand)continue;
      const layer=paper.parentElement;
      const previous=layer.getAttribute('transform');
      const clean=renderedContact(paper,hand.side,hand.point);
      let shifted;
      try{
        layer.setAttribute('transform',(previous?previous+' ':'')+'translate(20 0)');
        shifted=renderedContact(paper,hand.side,hand.point);
      }finally{
        if(previous===null)layer.removeAttribute('transform');
        else layer.setAttribute('transform',previous);
      }
      const restored=renderedContact(paper,hand.side,hand.point);
      return {clean,shifted,restored,failures:clean<=.35&&shifted>5&&restored<=.35?[]:
        ['Rendered grip oracle did not detect and recover from a deliberate 20-unit translation']};
    }
    throw Error('No held paper for rendered grip negative control');
  }finally{$('#stop-cycle').click();}
}

export async function runCase(config){
  await select(config);
  const host=app(), start=performance.now(), errors=new Set(), phases=[], holds=new Set();
  let frames=0,maxSlip=0,maxRenderedSlip=0,inkChanges=0,previousInk='',lidOpen=false,contentsInOpen=false,closedAfterLoad=false;
  const markers=new Map();
  const mark=(key,now)=>{if(!markers.has(key))markers.set(key,now);};
  const atlasWriting=new Set(),atlasInbound=new Set(),atlasOutbound=new Set();
  const activePaper=$('[data-prop="active-paper"]'), ink=activePaper.querySelector('[data-paper-shape="flat"] path:last-child');
  const capsule=$('[data-prop="capsule"]'),lid=capsule.querySelector('[data-capsule-lid]'),loaded=capsule.querySelector('[data-capsule-contents]');
  const screen=Object.fromEntries(Object.entries(names).map(([k,id])=>[k,$('[data-prop="'+id+'"]')]));
  const optic=$('[data-cast-part="moving-lens"]');
  const incoming=$('[data-prop="incoming-capsule"]'),rolled=activePaper.querySelector('[data-paper-shape="rolled"]');
  let inboundBeforeIntake=false;
  function sample(){
    const m=host.getMotion(),anchors=host.getAnchors(),now=performance.now();
    if(phases.at(-1)?.text!==m.phase)phases.push({text:m.phase,ms:Math.round(now-start)});
    for(const [k,h] of Object.entries(m.held)){
      holds.add(k);
      const p=m.props[k],r=p.rotation*Math.PI/180;
      const x=p.x+p.scale*(h.point.x*Math.cos(r)-h.point.y*Math.sin(r));
      const y=p.y+p.scale*(h.point.x*Math.sin(r)+h.point.y*Math.cos(r));
      const a=anchors[h.side+'Grip'];
      maxSlip=Math.max(maxSlip,Math.hypot(x-a.x,y-a.y));
      if(screen[k].parentElement?.getAttribute('data-grip-layer')!==h.side)errors.add(k+' not inside '+h.side+' grip');
      else maxRenderedSlip=Math.max(maxRenderedSlip,renderedContact(screen[k],h.side,h.point));
    }
    if(m.held.pen)mark('pen',now);
    if(m.props.paper?.visible)mark('printer',now);
    if(rolled.getAttribute('display')==='inline')mark('roll',now);
    if(/travelling inside the outbound/i.test(m.phase))mark('outlet',now);
    const line=ink.getAttribute('d');
    if(line&&line!==previousInk){
      previousInk=line;inkChanges++;
      const strokeId=ink.getAttribute('data-stroke-id');
      if(strokeId)mark('ink/'+strokeId,now);
      if(!m.held.pen||!m.props.paper.visible)errors.add('Ink changed without pen or paper');
      // Ink points and measured nib are both transformed by the displayed page.
      const end=line.match(/[-.\d]+[ ,]+[-.\d]+$/);
      if(end&&m.props.pen&&m.props.paper){
        const [lx,ly]=end[0].split(/[ ,]+/).map(Number);
        if(Math.hypot(lx+m.props.paper.x-m.props.pen.x,ly+m.props.paper.y-m.props.pen.y)>1)
          errors.add('Ink endpoint over 1 px from visible nib');
      }
    }
    if(lid.getAttribute('display')==='none')lidOpen=true;
    if(lidOpen&&lid.getAttribute('display')==='none'&&loaded.getAttribute('display')==='inline')contentsInOpen=true;
    if(contentsInOpen&&lid.getAttribute('display')==='inline')closedAfterLoad=true;
    if(incoming.getAttribute('display')==='inline'){
      inboundBeforeIntake=true;mark('intake',now);
      if(host.getState().received.length)errors.add('Receipt preceded arrival');
    }
    if(optic){
      const lens=optic.getAttribute('transform');
      if(/writing with/i.test(m.phase))atlasWriting.add(lens);
      if(/travelling into/i.test(m.phase))atlasInbound.add(lens);
      if(/travelling through|outbound tube|sending|departure/i.test(m.phase))atlasOutbound.add(lens);
    }
    frames++;
    return m.busy;
  }
  const completion=new Promise((resolve,reject)=>{
    function frame(){
      try {
        const busy=sample();
        if(!busy)return resolve();
        if(performance.now()-start>120000)return reject(new Error('Work cycle timed out'));
        requestAnimationFrame(frame);
      } catch(e){reject(e);}
    }
    requestAnimationFrame(frame);
  });
  $('#play-cycle').click();
  await completion;
  const state=host.getState(),m=host.getMotion(),counts=['received','completed','dispatched','delivered','reviews'].map(k=>state[k].length);
  const [,,send,,review]=expected[config.outcome];
  if(JSON.stringify(counts)!==JSON.stringify(expected[config.outcome]))errors.add('Incorrect work outcome: '+counts);
  if(state.phase!=='idle'||state.activeItem!==null||Object.keys(m.held).length)errors.add('Unsettled final state');
  if(!holds.has('paper')||(!config.reduced&&!inboundBeforeIntake))errors.add('Missing inbound or pickup');
  if(config.outcome!=='review'&&(!holds.has('pen')||inkChanges<3))errors.add('Missing held pen strokes');
  if(config.outcome==='review'&&(holds.has('pen')||holds.has('capsule')))errors.add('Review branched into work');
  if(send&&(!holds.has('cap')||!holds.has('capsule')||!closedAfterLoad))errors.add('Incomplete capsule handoff');
  if(config.outcome==='split'&&!holds.has('note'))errors.add('Missing separate review note');
  if(maxSlip>1e-5)errors.add('Hand contact slipped');
  if(maxRenderedSlip>.35)errors.add('Rendered hand contact slipped');
  if(state.queued.length!==0)errors.add('Unexpected remaining work in the single-sample queue');
  if($('#count-summary').textContent!=='Pending 0 · Received 1 · Completed '+counts[1]+' · Needs review '+review)
    errors.add('Rendered counters disagree');
  if($('#source-mode').textContent!=='Demonstration · No live connection')errors.add('Incorrect source identity');
  if(!$('#media-fallback').hidden)errors.add('Missing artwork');
  const trace=host.sound.trace().filter(e=>e.visualMs>=start);
  const scheduled=trace.filter(e=>e.disposition==='played');
  for(const reason of cueCoverage(config,trace))errors.add(reason);
  if(optic&&!config.reduced&&(atlasInbound.size<2||(send&&atlasOutbound.size<2)||(config.outcome!=='review'&&atlasWriting.size<2)))errors.add('Atlas optic did not vary during a tracked visual phase');
  // An independent rAF reader saw the displayed prop, first ink geometry or
  // outbound status on these frames. The audio scheduler and source clock are
  // reported separately. Negative deltas mean the scheduler ran first.
  const sync=[];
  for(const cue of scheduled){
    const marker=cue.name==='nib'?'ink/'+cue.id:cue.name;
    if(!markers.has(marker))continue;
    const frameMs=markers.get(marker);
    const pair={name:cue.name,id:cue.id,frameMs,scheduledMs:cue.scheduledMs,deltaMs:+(cue.scheduledMs-frameMs).toFixed(2)};
    if(cue.name==='nib')pair.visualStrokeId=marker.slice(4);
    sync.push(pair);
  }
  const timingVersion=currentTimingVersion;
  for(const reason of timingCoverage({...config,timingVersion},trace,sync))errors.add(reason);
  return {...config,timingVersion,sync,startMs:start,durationMs:Math.round(performance.now()-start),frames,counts,
    maxGripErrorPx:maxSlip,maxRenderedGripErrorPx:maxRenderedSlip,inkChanges,heldProps:[...holds],closedAfterLoad,phases,
    distinctAtlasLensPositions:{writing:atlasWriting.size,inbound:atlasInbound.size,outbound:atlasOutbound.size},
    cues:trace,failures:[...errors]};
}

let capture;
export async function startRecording(width,height) {
  const tap=app().sound.createCaptureStream();
  if(!tap?.stream?.getAudioTracks().length)throw new Error('No post-mix audio track');
  const canvas=document.createElement('canvas');canvas.width=width;canvas.height=height;
  const ctx=canvas.getContext('2d',{alpha:false});ctx.fillStyle='#171b19';ctx.fillRect(0,0,width,height);
  const video=canvas.captureStream(20);
  const stream=new MediaStream([...video.getVideoTracks(),...tap.stream.getAudioTracks()]);
  const mime=['video/webm;codecs=vp8,opus','video/webm'].find(MediaRecorder.isTypeSupported);
  const recorder=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:1800000});
  const chunks=[];recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
  const done=new Promise(resolve=>{recorder.onstop=()=>resolve(new Blob(chunks,{type:recorder.mimeType}));});
  capture={tap,canvas,ctx,recorder,video,done,frames:0};
  recorder.start(500);
}
export async function paintCompositorFrame(data){
  const c=capture;
  if(!c||c.recorder.state!=='recording')return;
  const image=new Image();
  image.src='data:image/jpeg;base64,'+data;
  await image.decode();
  if(c.recorder.state!=='recording')return;
  c.ctx.drawImage(image,0,0,c.canvas.width,c.canvas.height);c.frames++;
}
export async function finishRecording(){
  const c=capture;c.recorder.stop();
  const blob=await c.done;
  for(const t of c.video.getTracks())t.stop();
  c.tap.release();
  // Decode the encoded audio from the actual multiplexed VP8/Opus file.
  const decode=new AudioContext(), bytes=await blob.arrayBuffer();
  let audio;
  try{
    const buffer=await decode.decodeAudioData(bytes.slice(0));
    let peak=0,sum=0,active=0;
    for(let k=0;k<buffer.numberOfChannels;k++){
      const ch=buffer.getChannelData(k);
      for(const x of ch){const v=Math.abs(x);peak=Math.max(peak,v);sum+=v*v;if(v>.001)active++;}
    }
    audio={channels:buffer.numberOfChannels,seconds:buffer.duration,rate:buffer.sampleRate,peak,
      rms:Math.sqrt(sum/(buffer.length*buffer.numberOfChannels)),activeSamples:active};
  } finally{await decode.close();}
  const base64=await new Promise(resolve=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.slice(reader.result.indexOf(';base64,')+8));reader.readAsDataURL(blob);});
  capture=null;
  return {base64,bytes:blob.size,mime:blob.type,frames:c.frames,audio};
}
