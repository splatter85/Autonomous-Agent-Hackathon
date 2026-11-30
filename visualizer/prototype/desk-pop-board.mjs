// Finite window-mounted tally. The office owner supplies each witnessed count and scene time.
const NS='http://www.w3.org/2000/svg';
const ARRIVE=800,HOLD=10000,RETRACT=760;
const TOP=-50,LUG_X=36,LUG_Y=-5;
const windows={
  bright:{x:718,y:37,rim:[[644,30],[655,17],[669,6],[680,0],[800,0]]},
  study:{x:630,y:121,rim:[[561,122],[576,99],[595,79],[613,61],[636,44],[663,29],[692,15]]},
  observatory:{x:630,y:124,rim:[[561,74],[581,68],[606,60],[634,55],[665,51],[693,48]]},
  conservatory:{x:630,y:122,rim:[[561,113],[578,102],[595,92],[615,84],[638,79],[668,74],[693,71]]}
};
let serial=0;
const clamp=n=>Math.max(0,Math.min(1,n));
const ease=n=>{const t=clamp(n);return t*t*(3-2*t);};
function rimAt(rim,x){
  const i=rim.findIndex(p=>p[0]>=x);
  if(i<0)return rim.at(-1)[1];
  if(i===0)return rim[0][1];
  const [a,b]=[rim[i-1],rim[i]];return a[1]+(b[1]-a[1])*(x-a[0])/(b[0]-a[0]);
}
function add(p,tag,attrs={},label){
  const e=p.ownerDocument.createElementNS(NS,tag);
  for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);
  if(label!==undefined)e.textContent=label;
  p.append(e);return e;
}
const path=(p,d,fill,attrs={})=>add(p,'path',{d,fill,...attrs});
function gradient(defs,id,stops,horizontal=false){
  const g=add(defs,'linearGradient',{id,x1:0,y1:0,x2:horizontal?'100%':'0%',y2:horizontal?'0%':'100%'});
  for(const [offset,color] of stops)add(g,'stop',{offset,'stop-color':color});
  return 'url(#'+id+')';
}
const digitSegments=[
  'M3 0H12L14 2 12 4H3L1 2Z','M13 4L15 2V13L13 15 11.4 13V6Z',
  'M13 16L15 18V28L13 30 11.4 28V18Z','M3 28H11.8L14 30 12 32H3L1 30Z',
  'M1.9 16L3.7 18V26L1.6 29 0 27V18Z','M1.8 3L3.7 5V12.8L1.9 15 0 12.8V5Z',
  'M3.4 14H11.6L13.3 16 11.5 18H3.3L1.8 16Z'
];
const litSegments=['012345','12','01643','01623','5612','05623','056423','012','0123456','012356'];
function chain(parent,side){
  const x=side==='left'?-LUG_X:LUG_X;
  const g=add(parent,'g',{transform:'translate('+x+' '+LUG_Y+')','data-board-chain':side});
  let wide='',edge='',high='';
  for(let i=0;i<29;i++){
    const y=-7.2*i;
    if(i%2===0){
      wide+='M-2.65 '+(y-3)+'v-4.2a2.65 2.65 0 0 1 5.3 0v4.2a2.65 2.65 0 0 1 -5.3 0Z';
      high+='M-2.65 '+(y-4.3)+'v-3a2.65 2.65 0 0 1 2.1-2.5';
    }else{
      edge+='M-.75 '+(y-.6)+'q-1.05-4.3.3-8.8';
      high+='M-.75 '+(y-1.4)+'l-.2-3.8';
    }
  }
  path(g,wide,'none',{stroke:'#293a3d','stroke-width':2.8});
  path(g,wide,'none',{stroke:'#abada0','stroke-width':1.5});
  path(g,edge,'none',{stroke:'#263437','stroke-width':3.3,'stroke-linecap':'round'});
  path(g,edge,'none',{stroke:'#b6aa90','stroke-width':1.7,'stroke-linecap':'round'});
  path(g,high,'none',{stroke:'#f2e8c8','stroke-width':.7,'stroke-linecap':'round'});
  add(g,'g',{'data-board-chain-end':side});
}
function build(parent,room){
  const {x,y,rim}=windows[room],id='pop-score-'+(++serial)+'-';
  const root=add(parent,'g',{'data-desk-pop-board':'','pointer-events':'none',role:'img'});
  const defs=add(root,'defs');
  const brass=gradient(defs,id+'brass',[['0%','#faf0cc'],['24%','#c8a578'],['58%','#896942'],['82%','#d6b581'],['100%','#6b5139']]);
  const enamel=gradient(defs,id+'enamel',[['0%','#526565'],['18%','#344c4d'],['57%','#263b3d'],['100%','#182d30']]);
  const glass=gradient(defs,id+'glass',[['0%','#0b191c'],['55%','#142c2b'],['100%','#1d3734']]);
  const led=gradient(defs,id+'led',[['0%','#f5ffcc'],['32%','#d1ffaf'],['100%','#84dfae']]);
  const clip=add(defs,'clipPath',{id:id+'window',clipPathUnits:'userSpaceOnUse'});
  path(clip,'M'+rim.map(p=>p.join(' ')).join('L')+'V330H'+rim[0][0]+'Z','#fff');
  const aperture=add(root,'g',{'clip-path':'url(#'+id+'window)'});
  const carrier=add(aperture,'g',{'data-board-carrier':''});
  for(const side of ['left','right'])chain(carrier,side);
  const body=add(carrier,'g',{'data-board-case':''});
  const shell='M-48 0H48L55 6V30L49 36H-49L-55 30V7Z';
  path(body,shell,'#1a2525',{transform:'translate(1 2.4)',opacity:.54});
  for(const side of ['left','right']){
    const xx=side==='left'?-LUG_X:LUG_X;
    const lug=add(body,'g',{transform:'translate('+xx+' '+LUG_Y+')','data-board-lug':side});
    // The chain's last link interlaces the shackle. Its middle stays open.
    path(lug,'M-5.1 5.5V.1a5.1 5.1 0 0 1 10.2 0v5.4H2.9V.1a2.9 2.9 0 0 0-5.8 0v5.4Z',brass,{stroke:'#38423a','stroke-width':.8});
    path(lug,'M-4 1.6V-.4q.3-2.8 2.9-3.4','none',{stroke:'#f7e6b9','stroke-width':.8});
  }
  path(body,shell,brass,{stroke:'#3a3f39','stroke-width':1.7,'stroke-linejoin':'round'});
  path(body,'M-47 2H47L52.8 7.2V29L48 33.5H-48L-52.8 29V8Z',enamel,{stroke:'#5b5849','stroke-width':.9});
  path(body,'M-48 5H-20M-48 31H-20','none',{stroke:'#9da68b','stroke-width':.65});
  for(const xx of [-50.3,50.3])for(const yy of [7.8,28.5]){
    add(body,'circle',{cx:xx,cy:yy,r:1.45,fill:brass,stroke:'#263b39','stroke-width':.55});
    path(body,'M'+(xx-.65)+' '+(yy+.38)+'l1.3-.76','none',{stroke:'#544434','stroke-width':.5});
  }
  const label={x:-33.1,'text-anchor':'middle','font-family':'Arial, sans-serif','font-size':10.2,
    'font-weight':700,'letter-spacing':.51,fill:'#f4e5bd'};
  add(body,'text',{...label,y:15.6},'DESK');add(body,'text',{...label,y:26.6},'POPS');
  path(body,'M-14.7 2.5H43.7L47.4 6V29.6L43.9 33.2H-14.8L-18 30V5.8Z','#859080',{stroke:'#15282a','stroke-width':.95});
  path(body,'M-14.1 4H43.2L45.8 6.8V29L43.1 31.6H-14L-16.4 29.4V6.5Z',glass,{stroke:'#141f21','stroke-width':.9});
  path(body,'M-13.8 4.4H42.5L40.5 5.7H-15.1Z','#b5d4b9',{opacity:.23});
  const digits=[];
  for(let i=0;i<4;i++){
    const g=add(body,'g',{transform:'translate('+(-13.3+i*13.25)+' 5.2) scale(.72 .79)','data-board-digit':i});
    digits.push(digitSegments.map(d=>path(g,d,'#244238')));
  }
  const more=path(body,'M38.5 17.2H43M40.75 15V19.4','none',{stroke:'#c9fbb3','stroke-width':1.2,'stroke-linecap':'square',display:'none'});
  const title=add(root,'title',{'data-board-count':''});
  const guides=add(root,'g',{'data-board-guides':'',display:'none'});
  for(const [side,dx] of [['left',-LUG_X],['right',LUG_X]]){
    const px=x+dx,py=rimAt(rim,px);
    const guide=add(guides,'g',{transform:'translate('+px+' '+py+')','data-board-roof':side});
    path(guide,'M-4.8 -2H4.8V.7L3.3 2.6H-3.3L-4.8 .7Z',brass,{stroke:'#35423c','stroke-width':.8});
    path(guide,'M-2.5 .7H2.5V2.7H-2.5Z','#243331');
  }
  return {root,carrier,guides,display(count){
    const value=String(Math.min(9999,count)).padStart(4,'0');
    for(let i=0;i<4;i++){
      const active=litSegments[Number(value[i])];digits[i].forEach((p,j)=>p.setAttribute('fill',active.includes(String(j))?led:'#244238'));
    }
    more.setAttribute('display',count>9999?'inline':'none');title.textContent=count>9999?'9999+':String(count);
    root.setAttribute('aria-label','Desk pops, '+count);
  },x,y};
}

export function createDeskPopBoard({parent}){
  let art=null,current=null,disposed=false,lastId=null;
  function clear(){art?.root.remove();art=null;current=null;}
  function snapshot(){
    if(!current)return {phase:'absent',visible:false,count:0,room:null,started:null,holdUntil:null,position:null,anchors:null};
    const {phase,count,room,started,holdUntil,y}=current,{x,rim}=windows[room];
    const anchor=dx=>({roof:{x:x+dx,y:rimAt(rim,x+dx)},lug:{x:x+dx,y:y+LUG_Y}});
    return {phase,visible:current.visible,count,room,started,holdUntil,position:{x,y},anchors:{left:anchor(-LUG_X),right:anchor(LUG_X)}};
  }
  function advance(time){
    if(!current||!Number.isFinite(time)||time<current.time)return;
    const c=current,down=art.y;c.time=time;
    const arrived=c.entryStart+c.entryDuration;
    if(time<arrived){
      c.phase='descending';c.y=c.from+(down-c.from)*ease((time-c.entryStart)/c.entryDuration);
    }else if(time<c.holdUntil){c.phase='holding';c.y=down;}
    else if(time<c.holdUntil+RETRACT){c.phase='retracting';c.y=down+(TOP-down)*ease((time-c.holdUntil)/RETRACT);}
    else{clear();return;}
    if(c.y!==c.drawY){art.carrier.setAttribute('transform','translate('+art.x+' '+c.y+')');c.drawY=c.y;}
    const visible=c.y+39>Math.max(0,Math.min(rimAt(windows[c.room].rim,art.x-48),rimAt(windows[c.room].rim,art.x+48)));
    if(visible!==c.visible){c.visible=visible;art.guides.setAttribute('display',visible?'inline':'none');}
    if(c.phase!==c.drawPhase){art.root.setAttribute('data-board-phase',c.phase);c.drawPhase=c.phase;}
  }
  function record({id,count,time,room='bright'}={}){
    if(disposed||typeof id!=='string'||!id||id===lastId||!Number.isSafeInteger(count)||count<1||
      !Number.isFinite(time)||!Object.hasOwn(windows,room)||current&&time<current.time)return false;
    advance(time);
    if(current&&room===current.room&&count<=current.count)return false;
    if(current&&room!==current.room)clear();
    if(!current){
      art=build(parent,room);
      current={room,started:time,time,entryStart:time,entryDuration:ARRIVE,from:TOP,holdUntil:time+ARRIVE+HOLD};
    }else if(current.phase==='retracting'){
      const distance=art.y-current.y;
      current.entryStart=time;current.entryDuration=Math.max(160,ARRIVE*distance/(art.y-TOP));current.from=current.y;
      current.holdUntil=time+current.entryDuration+HOLD;
    }else current.holdUntil=Math.max(current.holdUntil,time+HOLD);
    lastId=id;current.count=count;art.display(count);advance(time);return true;
  }
  return {record,sample(time){advance(time);return snapshot();},cancel:clear,snapshot,dispose(){disposed=true;clear();}};
}
