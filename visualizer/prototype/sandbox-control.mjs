// Desk controls: Start/Stop work and Send more work, through desk_view.py --control (/sandbox/*).
// Fails closed: without that server (Studio, a plain file, desk_view without --control) the buttons stay
// disabled and say so. Start turns Run on; Stop signs the owner STOP (only a signed start releases it).
const COUNTS=[1,5,10];
const STATUS={on:'Working',off:'Idle: press Start work',held:'Stopped by owner: press Start work to release',unknown:'Run state unknown'};

export function mountSandboxControl({button,status,signal,fetchImpl=globalThis.fetch?.bind(globalThis),doc=globalThis.document,pollMs=3000}){
 let token='',run='unknown',action='start',busy=false,disposed=false,timer=0,work={running:false,sent:0,total:0};
 button.disabled=true;
 button.textContent='Start work';
 status.textContent='Desk controls not connected';
 let more=null,count=null,refreshing=false;
 const group=button.parentElement;
 if(doc?.createElement&&group?.append){
  count=doc.createElement('select');
  count.setAttribute('aria-label','How many jobs');
  for(const n of COUNTS){const o=doc.createElement('option');o.value=String(n);o.textContent='x'+n;count.append(o);}
  more=doc.createElement('button');
  more.type='button';more.disabled=true;more.textContent='Send more work';
  more.className='sandbox-more';
  const row=doc.createElement('span');row.className='sandbox-work';row.append(more,count);
  group.append(row);
 }
 function show(){
  // the click sends exactly what the button says; an unknown state still offers STOP
  action=run==='on'||run==='unknown'?'stop':'start';
  const running=action==='stop';
  button.textContent=running?'Stop work':'Start work';
  if(button.dataset)button.dataset.running=String(running);
  button.disabled=busy||!token;
  if(more)more.disabled=busy||!token||work.running;
  let text=STATUS[run]||STATUS.unknown;
  if(work.running)text+=` · sending ${work.sent}/${work.total}`;
  else if(work.error)text+=` · sending failed: ${work.error}`;
  status.textContent=text;
 }
 function offline(text='Desk controls not connected'){
  token='';run='unknown';button.disabled=true;if(more)more.disabled=true;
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
 const onMore=()=>{if(token&&!busy)post('/sandbox/work',{count:Number(count?.value||1)});};
 button.addEventListener?.('click',onRun,{signal});
 more?.addEventListener?.('click',onMore,{signal});
 refresh();
 if(fetchImpl&&pollMs)timer=setInterval(refresh,pollMs);
 const dispose=()=>{disposed=true;clearInterval(timer);};
 signal?.addEventListener?.('abort',dispose);
 return {dispose,refresh};
}
