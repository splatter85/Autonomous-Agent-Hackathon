// Original rear-aisle actors. The existing desk mask owns floor occlusion.
import {CART_STORY, cartComedyFrame} from './office-comedy.mjs';
import {BACKGROUND_COLLEAGUE_SCALE,OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
const NS='http://www.w3.org/2000/svg',clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>{x=clamp(x);return x*x*(3-2*x);};
export const VEHICLE_DURATION=Object.freeze({cleaner:14000,'delivery-cart':14500});
export const VEHICLE_KINDS=Object.freeze(Object.keys(VEHICLE_DURATION));
const dock=1588,cleaning=1380,entry=-70,stop=515,exit=1610;
export function vehicleFrame(kind,progress){
 const t=clamp(progress);
 if(kind==='cleaner'){
  const out=ease((t-.05)/.33),back=ease((t-.62)/.33),turn=ease((t-.52)/.10),sweep=t>=.38&&t<.52?12*Math.sin(Math.PI*(t-.38)/.14)**2:0,x=dock+(cleaning-dock)*(out-back)+sweep;
  return {x,y:OFFICE_AISLE_FLOOR_Y,phase:t<.05?'docked':t<.38?'departure':t<.52?'cleaning':t<.62?'turn':t<.95?'return':'docking',
   facing:turn<.5?-1:1,width:1-.36*Math.sin(Math.PI*turn),wheel:(x-dock)/8*180/Math.PI,visible:x>=1350&&x<=1500,complete:t>=.98};
 }
 if(kind!=='delivery-cart')throw RangeError('Unknown office vehicle');
 const x=entry+(stop-entry)*ease(t/.43)+(exit-stop)*ease((t-.57)/.43);
 return {x,y:OFFICE_AISLE_FLOOR_Y,phase:t<.43?'entry':t<.57?'stop':'exit',facing:1,width:1,wheel:(x-entry)/10*180/Math.PI,
  visible:(x>=470&&x<=550)||(x>=1320&&x<=1500),complete:t>=.98};
}
function n(p,tag,a={}){const e=p.ownerDocument.createElementNS(NS,tag);for(const [k,v]of Object.entries(a))e.setAttribute(k,String(v));p.append(e);return e;}
let finishSerial=0;
function finish(p,kind){
 const prefix='office-'+kind+'-'+(++finishSerial)+'-',defs=n(p,'defs',{'data-vehicle-finish':kind});
 function material(name,colors,diagonal=false){
  const id=prefix+name,g=n(defs,'linearGradient',{id,x1:'0%',y1:'0%',x2:diagonal?'100%':'0%',y2:'100%'});
  colors.forEach(([offset,color])=>n(g,'stop',{offset,'stop-color':color}));
  return 'url(#'+id+')';
 }
 const shell=kind==='cleaner'?['#ebecdd','#a8b9a6','#55746d','#426461']:['#e2e2cc','#b4bfa8','#586954','#414f46'];
 return {
  enamel:material('enamel',[[0,shell[0]],[.30,shell[1]],[.73,shell[2]],[1,shell[3]]],true),
  steel:material('steel',[[0,'#c2c8b8'],[.24,'#768475'],[.55,'#394942'],[1,'#26352f']]),
  glass:material('glass',[[0,'#6a8c81'],[.23,'#294541'],[.48,'#101e1d'],[1,'#283e36']]),
  rubber:material('rubber',[[0,'#53615b'],[.42,'#293531'],[1,'#1e2422']]),
  brass:material('brass',[[0,'#ebdcb0'],[.31,'#b89c60'],[.78,'#6f6744'],[1,'#928063']]),
  ...(kind==='cart'?{kraft:material('kraft',[[0,'#dfc499'],[.51,'#b8915c'],[1,'#98734d']],true),
   paper:material('paper',[[0,'#d8ddc8'],[.55,'#a1b09d'],[1,'#839582']],true)}:{})
 };
}
function wheel(p,x,y,r,m){
 const g=n(p,'g',{transform:'translate('+x+' '+y+')'});
 n(g,'circle',{r,fill:m.rubber,stroke:'#333f38','stroke-width':.8});
 const s=n(g,'g',{'data-vehicle-wheel':true});
 n(s,'circle',{r:r*.65,fill:m.steel,stroke:'#b2b9a5','stroke-width':.55});
 for(let a=0;a<360;a+=90)n(s,'path',{d:'M0 -2 V'+(-r*.50),transform:'rotate('+a+')',stroke:'#263731','stroke-width':1.25});
 n(s,'circle',{r:r*.19,fill:m.brass});
 return s;
}
function cleaner(parent){
 const dockGroup=n(parent,'g',{'data-vehicle-dock':true,transform:'translate('+dock+' 550)'});
 n(dockGroup,'path',{d:'M-37 0 H37 V-7 H-37Z',fill:'#353f3b'});n(dockGroup,'rect',{x:16,y:-43,width:16,height:39,rx:4,fill:'#78867c',stroke:'#42584d'});
 const g=n(parent,'g',{'data-office-vehicle':'cleaner'});n(g,'ellipse',{cx:0,cy:0,rx:35,ry:5,fill:'#1c2824',opacity:.2});
 const body=n(g,'g'),m=finish(body,'cleaner');
 const wheels=[wheel(body,-20,-8,8,m),wheel(body,20,-8,8,m)];
 n(body,'path',{d:'M-31 -11 L-28 -32 Q-25 -39 -16 -39 H19 Q27 -37 30 -28 L32 -13 Q25 -8 -23 -8Z',fill:m.rubber,stroke:'#293b34','stroke-width':1});
 n(body,'path',{d:'M-27 -20 L-23 -38 Q-19 -43 -10 -43 H14 Q23 -40 26 -35 L29 -22 Q2 -15 -27 -20Z',fill:m.enamel,stroke:'#435751','stroke-width':.85});
 n(body,'path',{d:'M-17 -41 L-15 -59 Q-14 -65 -8 -65 H10 Q15 -65 17 -58 L19 -42Z',fill:m.steel,stroke:'#435751','stroke-width':1});
 n(body,'path',{d:'M-26 -20 Q0 -15 28 -22 L27 -20 Q0 -11 -25 -18Z',fill:m.brass,opacity:.76});
 n(body,'rect',{x:-12,y:-60,width:24,height:12,rx:4,fill:m.glass,stroke:'#a5af8d','stroke-width':.75});
 n(body,'path',{d:'M-9.8 -57 Q0 -59 9 -57.6',fill:'none',stroke:'#c7e3d2','stroke-width':.65,opacity:.54});
 const sensor=n(body,'circle',{cx:-5,cy:-54,r:2.4,fill:'#a8e4c5'});
 n(body,'path',{d:'M-19 -35 Q-2 -39 16 -35',fill:'none',stroke:'#f4eed7','stroke-width':1.25,opacity:.63});
 n(body,'rect',{x:-9,y:-28,width:14,height:5,rx:1,fill:'#4e665d',stroke:'#a2ab90','stroke-width':.55});
 n(body,'path',{d:'M-7 -26.4 H2 M-7 -24.9 H1 M10 -27 h10 M10 -25 h10 M10 -23 h9',fill:'none',stroke:'#344c42','stroke-width':.68});
 const brush=n(body,'ellipse',{cx:-19,cy:-3,rx:12,ry:2.4,fill:'#725c45'});return {g,body,wheels,sensor,brush};
}
function cart(parent){
 const g=n(parent,'g',{'data-office-vehicle':'delivery-cart'});n(g,'ellipse',{cx:0,cy:0,rx:53,ry:6,fill:'#15241d',opacity:.2});
 const body=n(g,'g'),m=finish(body,'cart'),wheels=[wheel(body,-31,-10,10,m),wheel(body,31,-10,10,m)];
 n(body,'path',{d:'M-47 -16 H47 L43 -30 H-43Z',fill:m.rubber,stroke:'#2d3a32','stroke-width':1.1});
 n(body,'path',{d:'M-47 -30 L-39 -39 H38 L47 -30 L40 -23 H-40Z',fill:m.enamel,stroke:'#4c5c52','stroke-width':.9});
 n(body,'path',{d:'M-39 -39 V-57 H-34 V-40 M38 -39 V-60 H42 V-28',stroke:m.steel,'stroke-width':3,fill:'none','stroke-linecap':'round'});
 n(body,'path',{d:'M-32 -39 V-68 L-18 -77 L3 -70 V-39Z',fill:m.kraft,stroke:'#846643','stroke-width':1});
 n(body,'path',{d:'M-32 -68 L-18 -77 L3 -70 L-11 -61Z',fill:'#dfc397',stroke:'#aa8c62','stroke-width':.65});
 n(body,'path',{d:'M-11 -61 H3 V-39 H-11Z',fill:'#6b4b31',opacity:.23});
 n(body,'path',{d:'M-12.5 -61 L-8.5 -62 L-8.5 -39 H-12.5Z M-12.5 -61 L1 -71 L3 -70 L-8.5 -62Z',fill:'#efddb3',opacity:.83});
 n(body,'path',{d:'M-26 -56 L-18 -53 V-47 L-26 -49Z',fill:'#ead9b8',opacity:.9});
 n(body,'path',{d:'M-24.7 -54 L-24.7 -49 M-23 -53 V-49 M-21.6 -52.4 V-48.5 M-19.7 -51.5 V-48',fill:'none',stroke:'#776847','stroke-width':.54});
 n(body,'path',{d:'M9 -39 V-56 L22 -64 L36 -59 V-39Z',fill:m.paper,stroke:'#6c7d67','stroke-width':.9});
 n(body,'path',{d:'M9 -56 L22 -64 L36 -59 L23 -51Z',fill:'#dce0c9'});n(body,'path',{d:'M23 -51 V-39',stroke:'#ebe6c9','stroke-width':2.3,opacity:.86});
 n(body,'path',{d:'M-42 -40 H42 V-31 H-42Z',fill:m.steel,stroke:'#617469','stroke-width':.8});
 n(body,'rect',{x:38,y:-71,width:13,height:32,rx:4,fill:m.enamel,stroke:'#566b60','stroke-width':.8});n(body,'rect',{x:40,y:-69,width:9,height:9,rx:2,fill:m.glass});
 n(body,'circle',{cx:44.5,cy:-64.5,r:1.75,fill:'#b0e6c7'});
 n(body,'path',{d:'M-38 -38 H34 M-40 -27 H36',stroke:m.brass,'stroke-width':1,opacity:.85});
 n(body,'rect',{x:41,y:-27,width:6,height:8,rx:2,fill:m.glass});n(body,'path',{d:'M43 -25 V-21',stroke:'#d6ebbd','stroke-width':1.25,'stroke-linecap':'round'});return {g,body,wheels};
}
const cues={
 cleaner:[[.055,.13,'cleaner-motor','out',1380],[.625,.70,'cleaner-motor','return',1588],[.96,.99,'cleaner-dock','dock']],
 'delivery-cart':[[.065,.15,'cart-roll','entry',515],[.45,.55,'cart-chime','arrival'],[.60,.67,'cart-roll','exit',1610]]
};
const cartStoryCues=[
 [.065,.15,'cart-roll','entry',515],
 [.37,.44,'cart-chime','arrival'],
 [.71,.78,'cart-roll','exit',1610]
];
export function mountOfficeVehicle(parent,kind,{onCue=()=>{}}={}){
 const story=kind===CART_STORY, beats=story?cartStoryCues:cues[kind];
 const actor=kind==='cleaner'?cleaner(parent):cart(parent),played=new Set();let finished=false,last=null;
 let stoppedInView=false,reversedInView=false;
 if(story)actor.g.setAttribute('data-office-story',CART_STORY);
 return {sample(task,context={}){
  const f=story?cartComedyFrame(task.progress,task.variant,context.character,context.pose):vehicleFrame(kind,task.progress);
  last=f;actor.g.setAttribute('transform','translate('+f.x+' '+f.y+') scale('+BACKGROUND_COLLEAGUE_SCALE+')');actor.g.setAttribute('data-vehicle-phase',f.phase);actor.body.setAttribute('transform','scale('+f.width+' 1)');
  for(const w of actor.wheels)w.setAttribute('transform','rotate('+(f.wheel/BACKGROUND_COLLEAGUE_SCALE)+')');if(actor.sensor)actor.sensor.setAttribute('cx',f.facing*5);if(actor.brush)actor.brush.setAttribute('cx',f.facing*19);
  for(const [at,until,name,key,endX]of beats)if(!played.has(key)&&task.progress>=at&&task.progress<until){played.add(key);onCue(name,{id:'vehicle-'+task.id+'-'+key,x:f.x,endX:endX??f.x,intensity:.5,decorative:true});}
  if(story){
   if(f.phase==='stop'&&f.visible)stoppedInView=true;
   if(f.phase==='reverse'&&f.visible&&f.x<=538)reversedInView=true;
   f.payoff&&=stoppedInView&&reversedInView;
   actor.g.setAttribute('data-story-variant',f.variant);
  }
  finished=f.complete;return f;
 },needsCancel:()=>played.size>0&&!finished,
 retire(parent,now){
  if(!last||finished)return null;
  // Clear the working actor immediately; this purely visual route ends behind
  // a foreground fixture or outside the frame and never owns work state.
  const x=last.x,target=kind==='cleaner'?dock:x<120?entry:x<575?330:x<965?330:x<1280?1155:exit;
  const duration=Math.max(700,Math.min(2000,Math.abs(target-x)*6));
  const startWheel=last.wheel,radius=kind==='cleaner'?8:10;
  parent.append(actor.g);actor.g.setAttribute('data-vehicle-phase','interrupted-egress');
  actor.body.setAttribute('transform','scale(1 1)');
  if(actor.sensor)actor.sensor.setAttribute('cx',target>x?5:-5);
  return {sample(time){
   const u=clamp((time-now)/duration),pos=x+(target-x)*ease(u);
   actor.g.setAttribute('transform','translate('+pos+' '+OFFICE_AISLE_FLOOR_Y+') scale('+BACKGROUND_COLLEAGUE_SCALE+')');
   for(const w of actor.wheels)w.setAttribute('transform','rotate('+((startWheel+(pos-x)/radius*180/Math.PI)/BACKGROUND_COLLEAGUE_SCALE)+')');
   if(u>=1){actor.g.remove();return false;}return true;
  },remove:()=>actor.g.remove()};
 }};
}
