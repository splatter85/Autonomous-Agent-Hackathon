// Desk controls: Start/Stop work and Send more work, through desk_view.py --control (/sandbox/*).
// Fails closed: without that server (Studio, a plain file, desk_view without --control) the buttons stay
// disabled and say so. Start turns Run on; Stop signs the owner STOP (only a signed start releases it).
// Demo desks only (the server's state says demo.enabled): an input-rate choice (1-4 jobs a minute, a planned
// arrival rate, never a throughput claim) and a "Send test job" button that sends exactly one fresh fixture
// through the desk's own Mailpit. Elsewhere both stay hidden and the server refuses them.
// Measurements come only from the server's observed facts (work.measure, work.testJob); nothing is invented.
const COUNTS=[1,5,10,20];
const RATE_ONLY=20;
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
 else parts.push(t.item?`item ${t.item}`:'sent, not captured yet');
 if(t.inAt)parts.push(`in ${t.inAt}`);
 if(t.outAt)parts.push(`${DONE[t.outBasis]||'done'} ${t.outAt}`+(typeof t.latencySeconds==='number'?` (${secs(t.latencySeconds)} after capture)`:''));
 else if(t.item)parts.push('waiting for reply or report');
 return parts.join(' · ');
}

export function mountSandboxControl({button,status,signal,fetchImpl=globalThis.fetch?.bind(globalThis),doc=globalThis.document,pollMs=3000}){
 let token='',run='unknown',action='start',busy=false,disposed=false,timer=0,work={running:false,sent:0,total:0},demo=false;
 button.disabled=true;
 button.textContent='Start work';
 status.textContent='Desk controls not connected';
 let more=null,count=null,rate=null,mix=null,test=null,measure=null,testInfo=null,refreshing=false;
 const group=button.parentElement;
 if(doc?.createElement&&group?.append){
  count=doc.createElement('select');
  count.setAttribute('aria-label','How many jobs');
  for(const n of COUNTS){const o=doc.createElement('option');o.value=String(n);o.textContent='x'+n;if(n===RATE_ONLY)o.disabled=true;count.append(o);}
  more=doc.createElement('button');
  more.type='button';more.disabled=true;more.textContent='Send more work';
  more.className='sandbox-more';
  rate=doc.createElement('select');
  rate.setAttribute('aria-label','Arrival speed: 1× to 4× (1 to 4 jobs per minute)');
  rate.className='sandbox-rate';rate.hidden=true;rate.disabled=true;
  const paced=doc.createElement('option');paced.value='';paced.textContent='as the desk has room';rate.append(paced);
  for(const n of RATES){const o=doc.createElement('option');o.value=String(n);o.textContent=`${n}×`;o.title=`${n} planned arrival${n===1?'':'s'} per minute`;rate.append(o);}
  mix=doc.createElement('select');mix.setAttribute('aria-label','Demo input mix');mix.hidden=true;mix.disabled=true;
  for(const [value,label] of [['receiving','Receiving only'],['mixed','Receiving + calendar']]){const o=doc.createElement('option');o.value=value;o.textContent=label;mix.append(o);}
  test=doc.createElement('button');
  test.type='button';test.disabled=true;test.hidden=true;test.textContent='Send test job';
  test.className='sandbox-test';
  test.title='Demo desk only: sends exactly one fresh test fixture through this desk\'s local Mailpit to Intake';
  measure=doc.createElement('span');measure.className='sandbox-measure';measure.textContent='';measure.hidden=true;
  testInfo=doc.createElement('span');testInfo.className='sandbox-testjob';testInfo.textContent='';testInfo.hidden=true;
  testInfo.setAttribute('aria-live','polite');
  const row=doc.createElement('span');row.className='sandbox-work';row.append(more,count,rate,test,mix);
  if(row.style)row.style.flexWrap='wrap';
  group.append(row);
  // the facts lines sit right under the status line (CSSOM styles: no stylesheet or markup change needed)
  for(const el of [measure,testInfo])if(el.style){el.style.flex='0 0 100%';el.style.gridColumn='1 / -1';el.style.textAlign='end';el.style.fontSize='10px';el.style.lineHeight='1.25';}
  if(typeof status.after==='function')status.after(measure,testInfo);else group.append(measure,testInfo);
 }
 function rateValue(){return demo&&rate&&rate.value?Number(rate.value):null;}
 function show(){
  // the click sends exactly what the button says; an unknown state still offers STOP
  action=run==='on'||run==='unknown'?'stop':'start';
  const running=action==='stop';
  button.textContent=running?'Stop work':'Start work';
  if(button.dataset)button.dataset.running=String(running);
  button.disabled=busy||!token;
  if(more)more.disabled=busy||!token||work.running;
  if(rate){rate.hidden=!demo;rate.disabled=busy||!token||!demo||work.running;}
  if(test){test.hidden=!demo;test.disabled=busy||!token||!demo||work.running;}
  if(mix){mix.hidden=!demo||rateValue()===null;mix.disabled=mix.hidden||busy||!token||work.running;}
  if(count){
   const big=Array.from(count.options||count.children||[]).find(o=>o.value===String(RATE_ONLY));
   if(big){big.disabled=rateValue()===null;if(big.disabled&&count.value===String(RATE_ONLY))count.value='10';}
  }
  let text=STATUS[run]||STATUS.unknown;
  if(work.running)text+=` · sending ${work.sent}/${work.total}`;
  else if(work.error)text+=` · sending failed: ${work.error}`;
  status.textContent=text;
  if(measure){measure.textContent=describeMeasure(work);measure.hidden=!measure.textContent;}
  if(testInfo){testInfo.textContent=describeTestJob(work);testInfo.hidden=!testInfo.textContent;}
 }
 function offline(text='Desk controls not connected'){
  token='';run='unknown';demo=false;button.disabled=true;if(more)more.disabled=true;
  if(rate){rate.disabled=true;rate.hidden=true;}
  if(test){test.disabled=true;test.hidden=true;}
  if(mix){mix.disabled=true;mix.hidden=true;}
  for(const el of [measure,testInfo])if(el){el.textContent='';el.hidden=true;}
  button.textContent='Start work';status.textContent=text;
 }
 async function refresh(){
  if(disposed||!fetchImpl||refreshing)return;
  refreshing=true;
  try{
   const r=await fetchImpl('/sandbox/state',{cache:'no-store',signal});
   if(!r.ok)return offline();
   const s=await r.json();
   if(disposed)return;
   token=typeof s.token==='string'?s.token:'';run=s.run in STATUS?s.run:'unknown';
   work=s.work&&typeof s.work==='object'?s.work:{running:false,sent:0,total:0};
   demo=!!(s.demo&&s.demo.enabled===true);
   if(!token)return offline();
   show();
  }catch{ if(!disposed)offline(); }
  finally{refreshing=false;}
 }
 async function post(path,body){
  busy=true;show();
  try{
   const r=await fetchImpl(path,{method:'POST',signal,headers:{'Content-Type':'application/json','X-Desk-Control':token},body:JSON.stringify(body)});
   let message='';
   try{message=(await r.json()).message||'';}catch{message=r.ok?'':'refused ('+r.status+')';}
   busy=false;await refresh();
   if(message&&!disposed)status.textContent=message;
  }catch{busy=false;if(!disposed)offline();}
 }
 const onRun=()=>{if(token&&!busy)post('/sandbox/run',{action});};
 const onMore=()=>{
  if(!token||busy)return;
  const r=rateValue();
  post('/sandbox/work',r===null?{count:Number(count?.value||1)}:{count:Number(count?.value||1),rate:r,...(mix?.value==='mixed'?{calendar:true}:{})});
 };
 const onTest=()=>{if(token&&!busy&&demo)post('/sandbox/work',{count:1,test:true});};
 button.addEventListener?.('click',onRun,{signal});
 more?.addEventListener?.('click',onMore,{signal});
 test?.addEventListener?.('click',onTest,{signal});
 rate?.addEventListener?.('change',show,{signal});
 refresh();
 if(fetchImpl&&pollMs)timer=setInterval(refresh,pollMs);
 const dispose=()=>{disposed=true;clearInterval(timer);};
 signal?.addEventListener?.('abort',dispose);
 return {dispose,refresh};
}
