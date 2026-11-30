import {WORK_LIST_PATH,WORK_LIST_PROFILE} from './desk-orders.mjs';

export const CALENDAR_PATH = '/api/desk-calendar';
const ORDER = /^[0-9]{6,9}$/;
const STAMP = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/;
export function isDeskCalendarSource(source, location) {
  return !!location && ['http:', 'https:'].includes(location.protocol) &&
    ['127.0.0.1','[::1]'].includes(location.hostname) && source?.provenance==='producer' &&
    source.producer==='hermes-desk-view' && source.endpoint==='/observations.json';
}
export function projectCalendar(data, workList) {
  if(data?.status!=='ready'||!Array.isArray(data.events))return null;
  const orders=new Set(workList?.profile===WORK_LIST_PROFILE && workList.unreadable!==true && Array.isArray(workList.rows)
    ? workList.rows.filter(r=>typeof r?.number==='string'&&ORDER.test(r.number)).map(r=>r.number):[]);
  const formatters=new Map();
  const formats=zone=>{
    if(!formatters.has(zone))formatters.set(zone,{
      date:new Intl.DateTimeFormat('en-US',{weekday:'short',month:'long',day:'numeric',year:'numeric',timeZone:zone}),
      time:new Intl.DateTimeFormat('en-US',{hour:'numeric',minute:'2-digit',timeZone:zone,timeZoneName:'short'})
    });
    return formatters.get(zone);
  };
  const rows=[];
  for(const e of data.events){
    if(!e||typeof e.title!=='string'||!e.title.trim()||!STAMP.test(e.start_utc)||!STAMP.test(e.end_utc))return null;
    const start=Date.parse(e.start_utc),end=Date.parse(e.end_utc);
    if(!Number.isFinite(start)||!Number.isFinite(end)||end<=start)return null;
    let zone=e.timezone,f;
    try{if(typeof zone!=='string'||!zone)throw Error(); f=formats(zone);}catch{zone='UTC';f=formats(zone);}
    const day=f.date.format(start),endDay=f.date.format(end);
    rows.push({title:e.title, day, start:e.start_utc,end:e.end_utc, time:f.time.format(start),
      until:(endDay!==day?endDay+' · ':'')+f.time.format(end),zone,
      order:orders.has(e.order_id)?e.order_id:null});
  }
  return rows.sort((a,b)=>a.start.localeCompare(b.start)||a.title.localeCompare(b.title));
}

async function getJson(path,signal){
  const reply=await fetch(path,{method:'GET',mode:'same-origin',credentials:'omit',redirect:'error',
    referrerPolicy:'no-referrer',cache:'no-store',signal});
  if(!reply.ok||reply.redirected||!/^application\/json\b/i.test(reply.headers.get('content-type')||''))throw Error();
  return reply.json();
}
export function mountDeskCalendar({button,dialog,source,openOrder,lifetime,studio=false}){
  const heading=dialog.querySelector('h2'),status=dialog.querySelector('[role=status]'),agenda=dialog.querySelector('.calendar-agenda');
  const el=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n;};
  const say=text=>{if(status.textContent!==text)status.textContent=text;};
  let cycle=0,timer=null,active=null,last=null;
  function clear(){
    ++cycle;clearTimeout(timer);timer=null;active?.abort();active=null;last=null;agenda.replaceChildren();
  }
  function draw(rows) {
    const signature=JSON.stringify(rows);
    if(signature===last)return;
    last=signature;
    const focusedOrder=agenda.contains(document.activeElement)?document.activeElement.dataset.order:null;
    const fragment=document.createDocumentFragment();let day=null,list;
    for(const row of rows??[]){
      if(row.day!==day){
        day=row.day;const section=document.createElement('section');section.append(el('h3',day));
        list=document.createElement('ul');section.append(list);fragment.append(section);
      }
      const item=document.createElement('li'),start=el('time',row.time),end=el('time',row.until);
      start.dateTime=row.start;end.dateTime=row.end;start.title=row.start;end.title=row.end;
      const clock=el('div','');clock.className='calendar-clock';clock.append(start,' – ',end);
      item.append(clock,el('strong',row.title),el('small',row.zone));
      if(row.order){const b=el('button','View work order '+row.order);b.type='button';b.dataset.order=row.order;item.append(b);}
      list.append(item);
    }
    agenda.replaceChildren(fragment);
    if(focusedOrder)(Array.from(agenda.querySelectorAll('button')).find(b=>b.dataset.order===focusedOrder)??heading).focus({preventScroll:true});
  }
  async function poll(version){
    if(!dialog.open||version!==cycle||lifetime.aborted)return;
    if(!isDeskCalendarSource(source(),globalThis.location)||studio){
      draw(null);say('Open a running Agent Desk to see its bookings. Preview and imported work do not have a live calendar.');
    }else{
      const controller=new AbortController();active=controller;
      const timeout=setTimeout(()=>controller.abort(),4500);
      try{
        const [calendar,orders]=await Promise.all([getJson(CALENDAR_PATH,controller.signal),
          getJson(WORK_LIST_PATH,controller.signal).catch(()=>null)]);
        if(version!==cycle||lifetime.aborted||!dialog.open)return;
        const rows=projectCalendar(calendar,orders);
        draw(rows);
        say(rows===null?'Calendar unavailable. Retrying…':rows.length===0?'No confirmed bookings yet.':
          rows.length+' confirmed booking'+(rows.length===1?'':'s')+' · Event-local times');
        if(rows!==null)currentOrders=orders;
      }catch{
        if(version!==cycle||lifetime.aborted||!dialog.open)return;
        draw(null);say('Calendar unavailable. Retrying…');
      }finally{clearTimeout(timeout);if(active===controller)active=null;}
    }
    if(version===cycle&&dialog.open&&!lifetime.aborted)timer=setTimeout(()=>void poll(version),3500);
  }
  let currentOrders=null;
  button.addEventListener('click',()=>{
    if(dialog.open)return;clear();currentOrders=null;dialog.showModal();button.setAttribute('aria-expanded','true');
    heading.focus();say('Loading calendar…');void poll(cycle);
  },{signal:lifetime});
  dialog.querySelector('.calendar-close').addEventListener('click',()=>dialog.close(),{signal:lifetime});
  dialog.addEventListener('close',()=>{if(dialog.open)return;clear();currentOrders=null;button.setAttribute('aria-expanded','false');},{signal:lifetime});
  agenda.addEventListener('click',e=>{
    const number=e.target.closest('button')?.dataset.order;
    if(!number||!ORDER.test(number)||!currentOrders)return;
    dialog.close();openOrder(number,currentOrders);
  },{signal:lifetime});
  lifetime.addEventListener('abort',()=>{clear();if(dialog.open)dialog.close();},{once:true});
}
