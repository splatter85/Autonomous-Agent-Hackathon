// Browser-only C20 measurements. All output comes from the production effects graph.
export async function captureEffects() {
  const s = window.pixelPreview.sound;
  const cap = s.createCaptureStream();
  if (!cap) throw Error('Enabled capture stream unavailable');
  const meter = new AudioContext();
  await meter.resume();
  const module = new Blob([`class StereoMeasure extends AudioWorkletProcessor {
    process(inputs,outputs) {
      const channels=inputs[0];
      if (channels.length===2) {
        const sums=[0,0],peaks=[0,0];
        for(let c=0;c<2;c++) for(const x of channels[c]){
          sums[c]+=x*x;peaks[c]=Math.max(peaks[c],Math.abs(x));
        }
        this.port.postMessage({sums,peaks,n:channels[0].length});
      }
      return true;
    }
  } registerProcessor('stereo-measure',StereoMeasure);`],{type:'text/javascript'});
  const url = URL.createObjectURL(module);
  await meter.audioWorklet.addModule(url);
  URL.revokeObjectURL(url);
  const input = meter.createMediaStreamSource(cap.stream);
  const measure = new AudioWorkletNode(meter,'stereo-measure');
  const mute = meter.createGain();
  mute.gain.value=0;
  input.connect(measure).connect(mute).connect(meter.destination);
  let current;
  const recorder=new MediaRecorder(cap.stream,{mimeType:'audio/webm;codecs=opus'});
  const chunks=[];
  recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
  const stopped=new Promise(resolve=>recorder.onstop=resolve);
  measure.port.onmessage=({data})=>{
    if(!current)return;
    current.frames+=data.n;
    for(let c=0;c<2;c++){
      current.squareSum[c]+=data.sums[c];
      current.peak[c]=Math.max(current.peak[c],data.peaks[c]);
    }
  };
  const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
  const {anchors}=await fetch('./scene-calibration.json').then(r=>r.json());
  const rows=[];
  recorder.start();
  try{
    await wait(200);
    for(const [name,duration,route] of [['intake',1900,anchors.intakeRoute],['outlet',2050,anchors.outboundRoute],['director',650],['continuity',650]]){
      current={name,frames:0,squareSum:[0,0],peak:[0,0]};
      const played=s.cue(name,{id:'graph-'+name,epoch:s.snapshot().epoch,travelRoute:route});
      if(!played)throw Error('Graph cue refused: '+name);
      await wait(duration);
      rows.push({...current,trace:s.trace().at(-1)});
      current=null;
      await wait(100);
    }
  }finally{
    recorder.stop();
    await stopped;
    measure.disconnect();input.disconnect();mute.disconnect();
    cap.release();await meter.close();
  }
  const data=new Uint8Array(await new Blob(chunks).arrayBuffer());
  let binary='';
  for(let i=0;i<data.length;i+=8192)binary+=String.fromCharCode(...data.subarray(i,i+8192));
  const roleDb=10*Math.log10(rows[3].squareSum[0]/rows[2].squareSum[0]);
  if(rows.some(r=>r.frames===0||Math.min(...r.squareSum)<=0||Math.max(...r.peak)>=1)||
     !(rows[0].squareSum[0]>2*rows[0].squareSum[1]&&rows[1].squareSum[1]>2*rows[1].squareSum[0]&&roleDb < -7 && roleDb > -12)){
    throw Error('Meter limits failed: '+JSON.stringify({rows,roleDb}));
  }
  return {rows,roleDb,sampleRate:meter.sampleRate,base64:btoa(binary),
    mime:recorder.mimeType,captureChannels:2};
}

export async function decorations(kind){
  const stage=document.querySelector('#workstation'), s=pixelPreview.sound;
  const name=kind==='thumbs'?'affirmation':kind==='fireworks'?'rocket-flight':kind;
  const observed=[];
  const marker={'fireworks':'[data-rocket-effects] path','popper':'[data-confetti="0"]','desk-pop':'[data-pop-puff]'}[kind];
  let firstMarkerFrame=null,reportFrame=null,reportCueFrame=null;
  const select=document.querySelector('#life-kind');
  select.value=kind;
  document.querySelector('#preview-life').click();
  const initial=s.trace().length;
  const frames={thumbs:105,hat:280,popper:125,blower:135,fireworks:165,'desk-pop':145};
  for(let i=0;i<frames[kind];i++){
    const when=performance.now();
    await frame();
    if(marker && firstMarkerFrame===null && Number(stage.querySelector(marker)?.getAttribute('opacity'))>0)firstMarkerFrame=i;
    if(kind==='fireworks'&&reportFrame===null&&Number(stage.querySelector('[data-firework-burst]')?.getAttribute('opacity'))>0)reportFrame=i;
    if(kind==='fireworks'&&reportCueFrame===null&&s.trace().slice(initial).some(r=>r.name==='rocket-report'&&r.disposition==='played'))reportCueFrame=i;
    const row=s.trace().slice(initial).find(r=>r.name===name);
    if(row&&!observed.length){
      const prop=stage.querySelector('[data-celebration="'+kind+'"]');
      observed.push({frame:i,when,schedulerToFrameMs:row.scheduledMs-when,
        id:row.id,disposition:row.disposition,life:pixelPreview.getLife().foreground,
        propVisible:prop ? getComputedStyle(prop).display!=='none':null,
        bursts:stage.querySelectorAll('[data-firework-burst]').length});
    }
  }
  const rows=s.trace().slice(initial).filter(r=>r.name===name);
  if(observed.length!==1||rows.length!==1||rows[0].disposition!=='played'||
    observed[0].life!==kind || observed[0].schedulerToFrameMs>80 ||
    (kind==='fireworks'&&observed[0].bursts!==1))
    throw Error('Celebration qualification failed '+JSON.stringify({kind,observed,rows}));
  if(marker && (firstMarkerFrame===null || Math.abs(firstMarkerFrame-observed[0].frame)>1))
    throw Error('Cue missed first rendered effect marker: '+JSON.stringify({kind,firstMarkerFrame,observed}));
  if(kind==='fireworks'&&(reportFrame===null||reportCueFrame===null||Math.abs(reportFrame-reportCueFrame)>1||s.trace().slice(initial).filter(r=>r.name==='rocket-report').length!==1))throw Error('Rocket report was not synchronized to its rendered burst');
  return {kind,observation:observed[0],firstMarkerFrame,marker,reportFrame,reportCueFrame,ended:pixelPreview.getLife().foreground};
}

export async function wakeCases(){
  const {createIdlePerformance}=await import('../c18-idle.mjs');
  const s=pixelPreview.sound;
  const stage=document.querySelector('#workstation');
  const layer=document.createElementNS(stage.namespaceURI,'g');
  stage.appendChild(layer);
  const rows=[];
  try{
    for(const [character,kind,at] of [['pixel','soft',85000],['nexus','alarm',100000],['atlas','bird',85000]]){
      s.reset(s.snapshot().epoch+1);
      const seen=[];
      const idle=createIdlePerformance({scene:{officeLayer:layer,deskPropsLayer:layer},
        restingPen:{x:816,y:634,rotation:0},putPen:()=>{},onCue:e=>{
          const played=s.cue(e.cue,{...e,epoch:s.snapshot().epoch,visualMs:performance.now()});
          seen.push({name:e.cue,played,id:e.id,at:e.at,trace:s.trace().at(-1)});
        }});
      const context={character,scope:'authored-wake',eligible:true,quiet:true,basePose:{},neck:{x:768,y:425}};
      idle.sample({...context,time:0});
      const before=idle.sample({...context,time:at-16});
      if(seen.length)throw Error('Wake cue preceded the wake threshold');
      const frameStart=performance.now();
      const after=idle.sample({...context,time:at});
      const marker=layer.querySelector('[data-idle-wake]');
      const captured={character,kind,at,frameStart,before:before?.label,after:after?.label,marker:marker?.dataset.idleWake??null,
        opacity:marker?.getAttribute('opacity')??null};
      idle.sample({...context,time:at+16});
      const cue=seen[0];
      if(seen.length!==1||!cue.played||cue.name!=='wake-'+kind||cue.at!==at||
        (kind!=='soft'&&captured.marker!==kind)||cue.trace.scheduledMs-frameStart>80)throw Error('Wake mismatch '+JSON.stringify({captured,seen}));
      idle.cancel();
      if(layer.children.length)throw Error('Wake art survived cancellation');
      rows.push({...captured,cue,elapsedMs:cue.trace.scheduledMs-frameStart});
    }
  }finally{layer.remove();}
  return rows;
}
