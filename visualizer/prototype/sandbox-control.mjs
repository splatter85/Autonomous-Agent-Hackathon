// Desk controls: Start/Stop work and Send more work, through desk_view.py --control (/sandbox/*).
// Fails closed: without that server (Studio, a plain file, desk_view without --control) the buttons stay
// disabled and say so. Start turns Run on; Stop signs the owner STOP (only a signed start releases it).
// A marked demo can opt in to paced fixture arrivals by explicitly starting Work. Opening a
// Viewer or observing an externally-started Run never arms that timer. Send job is one fixture.
// Measurements come only from the server's observed facts (work.measure, work.testJob); nothing is invented.
const RATES=[1,2,3,4];
const STATUS={on:'Desk on',off:'Idle: press Start work',held:'Stopped by owner: press Start work to release',unknown:'Run state unknown'};
const DONE={'reply-delivered':'reply delivered','report-registered':'report registered'};

const secs=s=>typeof s==='number'&&Number.isFinite(s)?(s<120?`${Math.round(s)} s`:`${Math.floor(s/60)} min ${Math.round(s%60)} s`):'';

export function describeMeasure(work){
 const m=work&&typeof work.measure==='object'?work.measure:null;
 if(!m)return '';
 const parts=[];
 if(m.mode==='rate'&&m.inputPerMinute)parts.push(`Input rate ${m.inputPerMinute}/min (planned arrivals, not throughput)`);
 parts.push(`sent ${m.sent|0}`);
 if(typeof m.completed==='number')parts.push(`completed ${m.completed}`,`backlog ${m.backlog}`);
 else if(m.calendarMixed)parts.push('mixed jobs: see Work and Boss’s Calendar for outcomes');
 else if(m.sent)parts.push('completed unknown');
 if(m.uncertain)parts.push(`uncertain ${m.uncertain} (never resent)`);
 if(m.latency&&m.latency.count)parts.push(`completion time (capture to reply/report) median ${secs(m.latency.medianSeconds)}, max ${secs(m.latency.maxSeconds)}, n=${m.latency.count}`);
 if(work.capped)parts.push('backlog-capped: sending stopped');
 return parts.join(' · ');
}

export function describeTestJob(work){
 const t=work&&typeof work.testJob==='object'?work.testJob:null;
 if(!t)return '';
 const parts=[`Test job ${t.label||'?'}`];
 if(t.messageId)parts.push(`Message-ID ${t.messageId}`);
 if(t.result==='uncertain')parts.push('send uncertain (never resent)');
 else if(t.result==='pending')parts.push('send outcome not logged (never resent)');
 else if(t.result==='not-sent'||t.result==='refused')parts.push(`not delivered (${t.result})`);
 else if(!t.result)parts.push(t.batchState==='failed'||t.batchState==='stopped'?`not sent (${t.batchState})`:'sending');
 else if(t.result==='sent'||t.result==='dropped')parts.push(t.item?`sent, captured as item ${t.item}`:'sent, not captured yet');
 else parts.push('send not confirmed');
 if(t.inAt)parts.push(`in ${t.inAt}`);
 if(t.outAt)parts.push(`${DONE[t.outBasis]||'done'} ${t.outAt}`+(typeof t.latencySeconds==='number'?` (${secs(t.latencySeconds)} after capture)`:''));
 else if(t.item)parts.push('waiting for reply or report');
 return parts.join(' · ');
}

export function mountSandboxControl({button,status,signal,fetchImpl=globalThis.fetch?.bind(globalThis),doc=globalThis.document,pollMs=3000,
 setArrivalsTimer=setTimeout,clearArrivalsTimer=clearTimeout,
 wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))}){
 let token='',run='unknown',action='start',busy=false,disposed=false,timer=0,work={running:false,sent:0,total:0},demo=false;
 let freshHold=false,pending='',feedback='',lastTestBatch=null;
 let arrivalsTimer=null,arrivalsGeneration=0,arrivalsToken='',arrivalSending=false;
 button.disabled=true;
 button.textContent='Start work';
 status.textContent='Desk controls not connected';
 let more=null,rate=null,mix=null,test=null,measure=null,testInfo=null,refreshing=false;
 const group=button.parentElement;
 if(doc?.createElement&&group?.append){
  more=doc.createElement('button');
  more.type='button';more.disabled=true;more.textContent='Send 1 job';
  more.className='sandbox-more';
  rate=doc.createElement('select');
  rate.setAttribute('aria-label','Arrival speed: 1× to 4× (1 to 4 jobs per minute)');
  rate.className='sandbox-rate';rate.hidden=true;rate.disabled=true;
  rate.title='Demo arrival speed: 1x to 4x schedules 1 to 4 jobs per minute; it does not speed up the agent.';
  for(const n of RATES){const o=doc.createElement('option');o.value=String(n);o.textContent=n+'x';o.title=`${n} planned arrival${n===1?'':'s'} per minute`;rate.append(o);}
  rate.value='1';
  mix=doc.createElement('select');mix.setAttribute('aria-label','Demo input mix');mix.hidden=true;mix.disabled=true;
  for(const [value,label] of [['receiving','Receiving only'],['mixed','Receiving + calendar']]){const o=doc.createElement('option');o.value=value;o.textContent=label;mix.append(o);}
  test=doc.createElement('button');
  test.type='button';test.disabled=true;test.hidden=true;test.textContent='Send job';
  test.className='sandbox-test';
  test.title='Demo desk only: sends exactly one fresh test fixture through this desk\'s local Mailpit to Intake';
  measure=doc.createElement('span');measure.className='sandbox-measure';measure.textContent='';measure.hidden=true;
  testInfo=doc.createElement('span');testInfo.className='sandbox-testjob';testInfo.textContent='';testInfo.hidden=true;
  testInfo.setAttribute('aria-live','polite');
  const row=doc.createElement('span');row.className='sandbox-work';row.append(more,rate,test,mix);
  if(row.style)row.style.flexWrap='wrap';
  group.append(row);
  // the facts lines sit right under the status line (CSSOM styles: no stylesheet or markup change needed)
  for(const el of [measure,testInfo])if(el.style){el.style.flex='0 0 100%';el.style.gridColumn='1 / -1';el.style.textAlign='end';el.style.fontSize='10px';el.style.lineHeight='1.25';}
  if(typeof status.after==='function')status.after(measure,testInfo);else group.append(measure,testInfo);
 }
 function rateValue(){const n=Number(rate?.value);return demo&&RATES.includes(n)?n:null;}
 function disarmArrivals(){
  ++arrivalsGeneration;arrivalsToken='';
  if(arrivalsTimer!==null){clearArrivalsTimer(arrivalsTimer);arrivalsTimer=null;}
 }
 function scheduleArrival(){
  const r=rateValue();
  if(!arrivalsToken||!r||disposed)return;
  const generation=arrivalsGeneration;
  arrivalsTimer=setArrivalsTimer(async()=>{
   if(generation!==arrivalsGeneration||disposed)return;
   arrivalsTimer=null;
   const fresh=await refresh();
   if(generation!==arrivalsGeneration||disposed)return;
   const activeRate=rateValue();
   if(fresh&&activeRate&&token===arrivalsToken&&run==='on'&&!busy&&!arrivalSending&&!work.running&&doc?.hidden!==true){
    arrivalSending=true;feedback='';show();
    try{
     const result=await request('/sandbox/work',{count:1,rate:activeRate,...(mix?.value==='mixed'?{calendar:true}:{})});
     if(generation===arrivalsGeneration){
      feedback=result.accepted?result.message:result.knownRefusal?'Demo arrival refused. '+result.message:
       'Demo arrival outcome unknown. Automatic arrivals are off.';
      if(!result.accepted)disarmArrivals();
     }
    }catch{
     if(generation===arrivalsGeneration){disarmArrivals();feedback='Demo arrival outcome unknown. Automatic arrivals are off.';}
    }finally{
     arrivalSending=false;
     if(!disposed){show();await refresh();}
    }
   }
   if(generation===arrivalsGeneration)scheduleArrival();
  },60000/r);
 }
 function show(){
  // the click sends exactly what the button says; an unknown state still offers STOP
  action=run==='on'||run==='unknown'?'stop':'start';
  const running=action==='stop';
  button.textContent=pending==='start'?'Starting…':pending==='stop'?'Stopping…':running?'Stop work':'Start work';
  if(button.dataset)button.dataset.running=String(running);
  button.disabled=busy||!token;
  if(more){
   more.hidden=demo;
   more.disabled=demo||busy||!token||work.running||run!=='on';
   more.title='Queue one job. This does not start Work.';
  }
  if(rate){rate.hidden=!demo;rate.disabled=busy||arrivalSending||!token||!demo||work.running;}
  if(test){
   test.hidden=!demo;test.disabled=busy||arrivalSending||!token||!demo||work.running||(run!=='on'&&!freshHold);
   test.title=freshHold?'Release the fresh setup hold and send exactly one synthetic job. Does not enable automatic arrivals.':
    'Send exactly one synthetic job. Does not enable automatic arrivals.';
  }
  if(mix){mix.hidden=!demo;mix.disabled=mix.hidden||busy||arrivalSending||!token||work.running;}
  let text=STATUS[run]||STATUS.unknown;
  if(arrivalsToken)text+=arrivalSending?' · Sending one paced demo job.':' · Demo arrivals '+rateValue()+'x';
  if(work.running)text+=` · sending ${work.sent}/${work.total}`;
  else if(work.error)text+=` · sending failed: ${work.error}`;
  status.textContent=({start:'Starting… Waiting for Run confirmation',stop:'Stopping… Waiting for owner STOP',
   startTest:'Starting… No test job has been sent',test:'Submitting one test job…',more:'Submitting work…'})[pending]
   ||(feedback?`${text} · ${feedback}`:text);
  if(measure){measure.textContent=describeMeasure(work);measure.hidden=!measure.textContent;}
  if(testInfo){
   const currentTest=work.testJob?.batch!==lastTestBatch||(!pending&&!feedback);
   testInfo.textContent=currentTest?describeTestJob(work):'';testInfo.hidden=!testInfo.textContent;
  }
 }
 function offline(text='Desk controls not connected'){
  disarmArrivals();
  token='';run='unknown';demo=false;freshHold=false;button.disabled=true;
  if(more){more.disabled=true;more.textContent='Send 1 job';}
  if(rate){rate.disabled=true;rate.hidden=true;}
  if(test){test.disabled=true;test.hidden=true;}
  if(mix){mix.disabled=true;mix.hidden=true;}
  for(const el of [measure,testInfo])if(el){el.textContent='';el.hidden=true;}
  button.textContent='Start work';status.textContent=pending?`${status.textContent} (control readback unavailable)`:text;
 }
 async function refresh(){
  if(disposed||!fetchImpl||refreshing)return;
  refreshing=true;
  try{
   const r=await fetchImpl('/sandbox/state',{cache:'no-store',signal:boundedSignal(3500)});
   if(!r.ok){if(!disposed)offline();return false;}
   const s=await r.json();
   if(disposed)return;
   token=typeof s.token==='string'?s.token:'';run=s.run in STATUS?s.run:'unknown';
   work=s.work&&typeof s.work==='object'?s.work:{running:false,sent:0,total:0};
   demo=!!(s.demo&&s.demo.enabled===true);
   freshHold=demo&&run==='held'&&s.demo.freshSetupHold===true;
   if(!token)return offline();
   if(arrivalsToken&&(!demo||run!=='on'||arrivalsToken!==token||work.capped||work.error||doc?.hidden===true))disarmArrivals();
   show();
   return true;
  }catch{ if(!disposed)offline(); }
  finally{refreshing=false;}
 }
 function boundedSignal(ms){
  const deadline=AbortSignal.timeout(ms);
  return signal?AbortSignal.any([signal,deadline]):deadline;
 }
 async function request(path,body){
  const r=await fetchImpl(path,{method:'POST',signal:boundedSignal(15000),
   headers:{'Content-Type':'application/json','X-Desk-Control':token},body:JSON.stringify(body)});
  let data=null;
  try{data=await r.json();}catch{}
  return {accepted:r.ok&&data?.ok===true,knownRefusal:!r.ok&&r.status>=400&&r.status<500,
   message:typeof data?.message==='string'?data.message:''};
 }
 async function waitFor(expected){
  const until=Date.now()+7500;
  for(let i=0;i<16&&!disposed&&Date.now()<until;i++){
   await refresh();
   if(token&&run===expected)return true;
   await wait(400);
  }
  return false;
 }
 async function post(kind,body){
  busy=true;pending=kind;feedback='';show();
  try{
   if(kind==='start'||kind==='stop'||kind==='startTest'){
    const result=await request('/sandbox/run',body);
    if(!result.accepted){
     feedback=result.knownRefusal?`Control refused. ${result.message}`:'Control not confirmed; check Run before trying again.';
     if(kind==='startTest')feedback+=' No test job was sent.';
     return;
    }
    if(!await waitFor(kind==='stop'?'held':'on')){
     feedback=kind==='startTest'?'Start not confirmed. No test job was sent.':'Control submitted; state not confirmed.';
     return;
    }
    if(kind==='start'){
     if(demo&&token&&rateValue()&&doc?.hidden!==true){disarmArrivals();arrivalsToken=token;scheduleArrival();}
     return;
    }
    if(kind!=='startTest')return;
    pending='test';show();
   }
   const testJob=kind==='test'||kind==='startTest';
   if(disposed)return;
   const result=await request('/sandbox/work',testJob?{count:1,test:true}:body);
   feedback=result.accepted?(testJob?'Test job accepted; waiting for delivery evidence.':result.message)
    :result.knownRefusal?(testJob?'Test job rejected. ':'Work rejected. ')+result.message
    :'Submission outcome unknown; nothing was automatically retried.';
  }catch{
   feedback=kind==='startTest'&&pending==='startTest'?'Start outcome unknown. No test job was sent.':
    'Request outcome unknown; nothing was automatically retried.';
  }finally{
   pending='';busy=false;
   if(!disposed){show();await refresh();}
  }
 }
 const onRun=()=>{if(token&&!busy){if(action==='stop')disarmArrivals();post(action,{action});}};
 const onMore=()=>{
  if(!token||busy||demo||run!=='on'||work.running)return;
  post('more',{count:1});
 };
 const onTest=()=>{
  if(!token||busy||arrivalSending||!demo||work.running||(run!=='on'&&!freshHold))return;
  lastTestBatch=work.testJob?.batch??null;
  if(freshHold)post('startTest',{action:'start-demo-test'});else post('test');
 };
 button.addEventListener?.('click',onRun,{signal});
 more?.addEventListener?.('click',onMore,{signal});
 test?.addEventListener?.('click',onTest,{signal});
 rate?.addEventListener?.('change',()=>{
  if(arrivalsToken&&!arrivalSending){
   ++arrivalsGeneration;
   if(arrivalsTimer!==null)clearArrivalsTimer(arrivalsTimer);
   arrivalsTimer=null;scheduleArrival();
  }
  show();
 },{signal});
 doc?.addEventListener?.('visibilitychange',()=>{if(doc.hidden){disarmArrivals();show();}},{signal});
 doc?.defaultView?.addEventListener('pagehide',disarmArrivals,{signal});
 refresh();
 if(fetchImpl&&pollMs)timer=setInterval(refresh,pollMs);
 const dispose=()=>{disposed=true;disarmArrivals();clearInterval(timer);};
 signal?.addEventListener?.('abort',dispose);
 return {dispose,refresh};
}
