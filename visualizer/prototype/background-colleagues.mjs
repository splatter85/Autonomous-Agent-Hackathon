import {createColleagueWardrobe} from './cowboy-hats.mjs';
import {mountColleaguePart,mountColleagueBone} from './colleague-photoreal.mjs';

// Original rear-room colleagues. Coordinates are local to the floor between their feet.
// Stage-space size for human-scale supporting cast. Apply at each floor anchor
// before converting a world-space target to rig space. Never scale the parent
// scene or the prop with the robot: their floor/counter/sheet marks are fixed.
export const BACKGROUND_COLLEAGUE_SCALE=1.44;
// The pale baseboard in the photo is wall trim, not a floor strip. Feet,
// wheels, and footing shadows sit on the hidden aisle floor below the existing
// desk-foreground mask. Keep the mask and the foreground Worker unchanged.
export const OFFICE_AISLE_FLOOR_Y=550;
const SVG = 'http://www.w3.org/2000/svg';
const DESIGNS = {
  lark: {walk:true, hip:47, span:13, shoulder:[20,-94], neck:-111, mouth:-127, stride:44, lift:11, bob:8.5,
    enamel:['#f6efdb','#adb6ab','#586761','#293b3a'], trim:['#fff2cf','#c09b60','#645033'], eye:'#f9d992'},
  spool: {walk:false, hip:35, span:22, shoulder:[29,-80], neck:-98, mouth:-102, stride:32, lift:0,
    enamel:['#d6e7dc','#89a99f','#386460','#243f43'], trim:['#f4e0ae','#ad8e5e','#5b4a37'], eye:'#b2ebdf'},
  pip: {walk:true, hip:34, span:17, shoulder:[23,-83], neck:-98, mouth:-103, stride:34, lift:9, bob:7,
    enamel:['#f3e9e0','#a9a0a5','#645b68','#383e4b'], trim:['#ffdfb1','#c48a57','#785338'], eye:'#a8edf5'}
};
export const COLLEAGUE_DESIGNS = Object.freeze(Object.keys(DESIGNS));
let serial=0;
function node(parent,name,attrs={}) {
  const el=document.createElementNS(SVG,name);
  for(const [k,v] of Object.entries(attrs)) el.setAttribute(k,String(v));
  parent.append(el); return el;
}
function path(parent,d,fill,stroke='none',width=1){
  return node(parent,'path',{d,fill,stroke,'stroke-width':stroke==='#536664'?width*.68:width,'stroke-linejoin':'round','stroke-linecap':'round'});
}
const circle=(p,cx,cy,r,fill,stroke='none',width=1)=>node(p,'circle',{cx,cy,r,fill,stroke,'stroke-width':stroke==='#536664'?width*.68:width});
const ellipse=(p,cx,cy,rx,ry,fill)=>node(p,'ellipse',{cx,cy,rx,ry,fill});
const round=n=>Math.round(n*100)/100;
const at=(x,y)=>'translate('+round(x)+' '+round(y)+')';
function metal(parent,id,palette,stops) {
  const grad=node(parent,'linearGradient',{id,x1:'12%',y1:'0%',x2:'84%',y2:'100%'});
  palette.forEach((color,i)=>node(grad,'stop',{offset:stops[i]+'%','stop-color':color}));
  return 'url(#'+id+')';
}
function dome(parent,id,palette) {
  const grad=node(parent,'radialGradient',{id,cx:'29%',cy:'16%',r:'91%',fx:'24%',fy:'13%'});
  [[0,palette[0]],[17,palette[0]],[37,palette[1]],[67,palette[2]],[89,palette[3]],[100,palette[2]]]
    .forEach(([offset,color])=>node(grad,'stop',{offset:offset+'%','stop-color':color}));
  return 'url(#'+id+')';
}
function materials(defs,id,s) {
  const shine=node(defs,'radialGradient',{id:id+'shine',cx:'25%',cy:'20%',r:'74%'});
  node(shine,'stop',{offset:'0%','stop-color':'#fff9e5','stop-opacity':'.91'});
  node(shine,'stop',{offset:'41%','stop-color':'#fff9e5','stop-opacity':'.39'});
  node(shine,'stop',{offset:'100%','stop-color':'#fff9e5','stop-opacity':'0'});
  const diode=node(defs,'radialGradient',{id:id+'diode',cx:'46%',cy:'48%',r:'56%'});
  node(diode,'stop',{offset:'0%','stop-color':'#fcffed','stop-opacity':'.94'});
  node(diode,'stop',{offset:'59%','stop-color':s.eye,'stop-opacity':'.92'});
  node(diode,'stop',{offset:'100%','stop-color':s.eye,'stop-opacity':'.24'});
  return {
    plate:dome(defs,id+'shell',s.enamel),
    trim:metal(defs,id+'trim',[s.trim[0],s.trim[1],s.trim[0],s.trim[2],s.trim[1]],[0,30,39,76,100]),
    steel:metal(defs,id+'metal',['#d2dacf','#647b7c','#dbe1d2','#405557','#233238','#687777'],[0,22,32,56,79,100]),
    rubber:metal(defs,id+'rubber',['#55615f','#273438','#111c22','#334044'],[0,28,78,100]),
    glass:metal(defs,id+'glass',['#627979','#38555a','#13242b','#0e1920','#27373b'],[0,21,40,81,100]),
    ink:'#536664',edge:s.enamel[0],shine:'url(#'+id+'shine)',eye:s.eye,diode:'url(#'+id+'diode)',
    rim:metal(defs,id+'rim',[s.enamel[0],s.enamel[2],s.enamel[3],'#233639'],[0,29,72,100]),
    ceramic:metal(defs,id+'ceramic',['#faf0d5','#d6c6a1','#a78f76','#e8d5b8'],[0,38,82,100]),
    gasket:'#263731'
  };
}
function bolt(p,x,y,r,m) {
  circle(p,x,y,r,m.rubber);circle(p,x-.25,y-.45,r*.64,m.steel);
}
function optic(p,x,y,r,m) {
  circle(p,x,y,r,m.steel,m.ink,1.2);
  circle(p,x,y,r*.82,m.rubber);
  circle(p,x,y-r*.03,r*.71,m.glass);
  circle(p,x,y,r*.57,m.diode);
  circle(p,x+.4,y+.5,r*.27,'#17292e');
  ellipse(p,x-r*.23,y-r*.29,r*.23,r*.095,'#fff9e9');
  ellipse(p,x+r*.28,y+r*.25,r*.10,r*.055,'#8cd0cf');
}
function lark(parent,head,m){
  path(parent,'M-21 -99 Q-14 -109 0 -110 L16 -103 Q23 -99 21 -88 L14 -55 L5 -46 L-9 -48 L-18 -59Z',m.plate,m.ink,2.1);
  path(parent,'M-18 -98 Q-6 -106 2 -106 L0 -99 Q-10 -98 -16 -90Z',m.shine);
  path(parent,'M-19 -89 L-15 -65 L-8 -53 L-3 -50 L-10 -50 L-17 -60Z',m.rim);
  path(parent,'M-8 -54 L1 -50 L12 -57 L8 -50 L4 -47 L-4 -48Z',m.gasket);
  path(parent,'M-13 -91 L1 -97 L13 -96','none',m.edge,1.7).setAttribute('opacity','.64');
  path(parent,'M-19 -75 L-3 -70 L16 -77 L13 -62 L-2 -55 L-15 -61Z',m.glass,m.ink,1.2);
  path(parent,'M-18 -74 L-3 -70 L14 -76 L11 -73 L-3 -68 L-17 -71Z',m.steel).setAttribute('opacity','.64');
  path(parent,'M-11 -66 L2 -62 L10 -65','none',m.trim,2.3);
  path(parent,'M-6 -93 L8 -97 L10 -87 L-4 -83Z',m.trim,m.ink,1);
  path(parent,'M10 -100 L17 -95 L14 -81 L10 -78Z',m.steel);
  path(parent,'M-16 -86 L-13 -72','none','#d1d5bd',1.4);
  bolt(parent,-13,-71,2,m);bolt(parent,12,-80,1.7,m);
  path(parent,'M-5 -108 L-6 -120 L1 -125 L8 -119 L8 -109Z',m.steel,m.ink,1.6);
  path(head,'M-19 -153 L5 -161 L26 -153 L31 -140 L19 -127 L1 -123 L-22 -130 L-27 -141Z',m.plate,m.ink,2.2);
  path(head,'M-23 -147 L3 -155 L21 -149 L4 -146 L-21 -140Z',m.shine);
  path(head,'M-23 -148 L4 -158 L24 -151 L27 -147 L5 -153 L-22 -143Z',m.rim);
  path(head,'M-19 -151 L4 -157 L21 -151','none',m.edge,1.2).setAttribute('opacity','.8');
  path(head,'M-24 -134 L-20 -130 L2 -125 L22 -130 L19 -127 L1 -123 L-22 -130Z',m.rim);
  path(head,'M-21 -139 L0 -146 L26 -143 L25 -134 L2 -128 L-22 -132Z',m.glass,m.ink,1.3);
  path(head,'M-20 -139 L0 -146 L24 -143 L23 -141 L0 -143 L-20 -137Z',m.steel).setAttribute('opacity','.57');
  optic(head,-9,-137,7.3,m);optic(head,13,-139.5,5,m);
  path(head,'M-17 -141 L1 -144 L11 -143','none','#d6e6d1',.95).setAttribute('opacity','.36');
  bolt(head,-21.5,-139,1.35,m);bolt(head,23,-137,1.25,m);
  path(head,'M-13 -126 L3 -121 L16 -126 L11 -121 L1 -119Z',m.trim,m.ink,1);
  path(head,'M-23 -141 L-29 -146 L-29 -153','none',m.steel,3.3);
  circle(head,-29,-154,2.5,m.trim);bolt(head,24,-147,2.1,m);
}
function spool(parent,head,m,service){
  path(parent,'M-31 -78 Q-34 -91 -20 -95 Q0 -102 21 -94 Q35 -91 33 -76 L28 -44 Q25 -35 1 -32 Q-23 -35 -29 -43Z',m.plate,m.ink,2.3);
  path(parent,'M-29 -79 Q-1 -69 31 -83 L29 -72 Q1 -60 -29 -69Z',m.trim,m.ink,1.2);
  path(parent,'M-27 -80 Q-28 -90 -14 -93 Q-8 -95 0 -94 Q-15 -92 -20 -82Z',m.shine);
  path(parent,'M-30 -73 Q-11 -61 12 -67 L31 -76 L29 -70 Q0 -55 -28 -66Z',m.rim);
  path(parent,'M-26 -64 Q-8 -55 16 -62','none',m.edge,1.2).setAttribute('opacity','.66');
  path(parent,'M-26 -40 Q-3 -26 24 -42 L22 -37 Q4 -29 -14 -34Z',m.gasket);
  path(parent,'M24 -89 Q33 -78 25 -70 L21 -69 L23 -79Z',m.steel);
  bolt(parent,-23,-78,2,m);bolt(parent,23,-81,2,m);
  path(parent,'M-22 -56 Q-4 -51 13 -55 L12 -43 Q-4 -40 -21 -48Z',m.glass,m.ink,1.2);
  for(const x of [-14,-8,-2])path(parent,'M'+x+' -51 v5','none','#94a7a0',1.8);
  path(parent,'M17 -63 l7 -2 -1 15 -6 2Z',m.shine);
  path(parent,'M-9 -97 L-9 -107 L10 -109 L11 -96Z',m.rubber,m.ink,1.5);
  path(head,'M-34 -122 Q-29 -134 -5 -136 Q18 -138 30 -126 L35 -114 Q32 -100 7 -98 L-16 -100 Q-30 -102 -34 -112Z',m.plate,m.ink,2.3);
  path(head,'M-30 -122 Q-21 -134 5 -132 Q19 -132 26 -126 L12 -125 Q-13 -128 -30 -120Z',m.shine);
  path(head,'M-31 -121 Q-6 -130 31 -123 L32 -116 Q-3 -119 -31 -112Z',m.rim);
  path(head,'M-30 -122 Q-8 -130 23 -126','none',m.edge,1.2).setAttribute('opacity','.66');
  path(head,'M-22 -125 Q-10 -131 7 -130 Q14 -130 19 -128','none','#f5f5df',.8);
  path(head,'M-28 -118 Q-2 -126 29 -119 L27 -109 Q1 -103 -26 -111Z',m.glass,m.ink,1.5);
  path(head,'M-27 -118 Q-2 -125 27 -119 L25 -117 Q-1 -122 -26 -116Z',m.steel).setAttribute('opacity','.59');
  path(head,'M-26 -115 Q-6 -121 24 -118','none','#cbeee6',.85).setAttribute('opacity','.37');
  bolt(head,-28,-112.5,1.7,m);bolt(head,29,-115,1.7,m);
  path(head,'M-18 -115 Q-2 -119 16 -115','none','#315452',4.45);
  path(head,'M-18 -115 Q-2 -119 16 -115','none',m.eye,2.65);
  path(head,'M4 -118 L4 -113','none','#e6fff0',1.65);
  path(head,'M-13 -104 Q-3 -101 9 -104','none',m.trim,2.4);
  path(head,'M12 -105 L22 -108 L22 -104 L15 -102Z',m.rim);
  path(head,'M14 -106 l2 -.6 m1.8 -.6 l2 -.6','none',m.edge,.65);
  if(service){
    path(head,'M17 -132 L18 -143 L25 -148','none',m.steel,3.4);
    circle(head,26,-149,4.4,m.trim,m.ink,1.4);
    path(parent,'M4 -88 l11 -2 3 8 -12 3Z',m.trim,m.ink,1);
  }
}
function pip(parent,head,m){
  path(parent,'M-24 -84 Q-14 -96 -1 -96 Q17 -96 26 -83 L26 -65 Q19 -42 1 -37 Q-15 -40 -23 -58Z',m.plate,m.ink,2.2);
  path(parent,'M-18 -84 Q-12 -90 0 -92 L7 -87 L0 -78 L-17 -75Z',m.shine);
  path(parent,'M-22 -72 Q1 -83 24 -78 L24 -69 Q1 -73 -21 -63Z',m.rim);
  path(parent,'M-19 -76 Q-5 -83 14 -83','none',m.edge,1.25).setAttribute('opacity','.7');
  path(parent,'M-19 -65 Q-6 -61 3 -63 L17 -72 L15 -55 Q5 -46 -3 -46 L-16 -53Z',m.steel,m.ink,1.2);
  circle(parent,-3,-66,7,m.trim,m.ink,1.4);circle(parent,-3,-66,3.1,m.glass);
  path(parent,'M-13 -55 Q-2 -50 10 -54 L7 -49 Q-2 -46 -10 -49Z',m.rim);
  for(const x of [-7,-3,1,5])path(parent,'M'+x+' -52 l2 2','none',m.edge,.7);
  path(parent,'M16 -88 L22 -82 L21 -71 L17 -75Z',m.steel);
  bolt(parent,-17,-69,2,m);bolt(parent,15,-73,1.8,m);
  path(parent,'M-8 -97 L-8 -105 L9 -105 L10 -96Z',m.rubber,m.ink,1.4);
  path(head,'M-28 -121 Q-25 -139 -8 -145 Q2 -148 17 -143 Q29 -137 31 -124 L25 -108 Q15 -99 2 -99 Q-15 -101 -27 -110Z',m.plate,m.ink,2.2);
  path(head,'M-28 -125 Q-21 -143 -5 -147 L17 -143 L28 -132 L7 -136 L-12 -128 L-26 -119Z',m.trim,m.ink,1.4);
  path(head,'M-21 -134 Q-10 -145 2 -145 Q12 -145 19 -140','none','#fff0d4',1.1);
  path(head,'M-20 -123 Q-10 -133 3 -132 Q17 -132 22 -121 L17 -107 L-3 -103 L-18 -111Z',m.glass);
  path(head,'M-24 -122 Q-14 -137 3 -136 Q18 -136 26 -122 L21 -111 L16 -126 Q3 -134 -11 -125L-20 -116Z',m.rim);
  path(head,'M-22 -127 Q-10 -139 6 -138 L17 -135','none',m.edge,1.2).setAttribute('opacity','.75');
  circle(head,1,-118,14.8,m.gasket);
  circle(head,1,-118,13.3,m.trim);
  path(head,'M-11 -124 Q-6 -134 6 -130 Q13 -129 16 -122','none',m.edge,1).setAttribute('opacity','.76');
  optic(head,1,-118,12,m);bolt(head,-23,-115,2.9,m);bolt(head,25,-119,2.9,m);
  path(head,'M-20 -111 L-9 -104 L1 -103 L12 -106','none',m.rim,2.2);
  bolt(head,-15.5,-115,1.45,m);
  path(head,'M-11 -105 L-3 -102 L11 -104','none',m.edge,1.6);
}

const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
const blend=t=>t*t*(3-2*t);

// Footfall anchors are expressed in scene space. A planted foot stays on the
// same point while the hip advances; both feet close onto the mark at each stop.
export function colleagueGait(design,x,from,to,scale=1){
  const spec=DESIGNS[design],len=to-from;
  if(!spec.walk||Math.abs(len)<.001)return {bob:0,feet:[-1,1].map(sign=>({x:sign*spec.span,y:0,angle:0,planted:true}))};
  const steps=Math.max(2,2*Math.ceil(Math.abs(len)/(scale*spec.stride*2)));
  const q=clamp((x-from)/len,0,1)*steps,index=Math.min(Math.floor(q),steps-1),f=q-index;
  const anchor=k=>k<0?from:k>=steps-2?to:from+(k+1.5)*len/steps;
  // The torso rises only as the stance leg extends in mid-step. Both pickup
  // and touchdown are settled; the shadow and the stance foot never bob.
  const step=f>0&&f<1?Math.sin(Math.PI*f)**2:0;
  const feet=[-1,1].map((sign,foot)=>{
    const swing=index%2===foot,prior=swing?index-2:index-1;
    const a=anchor(prior),b=swing?anchor(index):a;
    const lift=swing?step:0;
    return {x:sign*spec.span+(a+(b-a)*blend(f)-x)/scale,y:-spec.lift*lift,
      angle:swing?Math.sign(len)*7*Math.sin(2*Math.PI*f)*lift:0,planted:!swing||step===0};
  });
  return {bob:step?-spec.bob*step:0,feet};
}

export function colleagueFeet(design,x,from,to,scale=1){
  return colleagueGait(design,x,from,to,scale).feet;
}
function beam(p,width,metal,m,cast,part){
  const outline=path(p,'', 'none',m.rubber,width*.88);
  const cap=path(p,'','none',metal,width*.72);
  const glint=path(p,'','none',m.edge,width*.11);
  const photo=mountColleagueBone(p,cast,part,width*.94);
  return (a,b)=>{
    const d='M'+round(a.x)+' '+round(a.y)+'L'+round(b.x)+' '+round(b.y);
    // The tube is lit on the room-facing surface, not painted with a stripe
    // through its centre. Only its paint moves; both actual joints stay put.
    const dx=b.x-a.x,dy=b.y-a.y,length=Math.hypot(dx,dy)||1,flip=dx<0?-1:1;
    const ox=dy/length*width*.18*flip,oy=-Math.abs(dx/length)*width*.18;
    const from={x:a.x+dx*.13+ox,y:a.y+dy*.13+oy},to={x:b.x-dx*.15+ox,y:b.y-dy*.15+oy};
    outline.setAttribute('d',d);cap.setAttribute('d',d);
    glint.setAttribute('d','M'+round(from.x)+' '+round(from.y)+'L'+round(to.x)+' '+round(to.y));
    photo?.(a,b);
  };
}
function bearing(p,r,m,armSide=null){
  const g=node(p,'g',armSide===null?{}:{'data-colleague-elbow':armSide});
  circle(g,0,0,r,m.rubber);circle(g,0,0,r*.78,m.steel);circle(g,0,0,r*.56,m.rubber);
  circle(g,-r*.08,-r*.10,r*.36,m.trim);circle(g,0,0,r*.17,m.gasket);
  return pos=>g.setAttribute('transform',at(pos.x,pos.y));
}
function leg(p,sign,s,m,cast){
  const upper=beam(p,8,m.steel,m,cast,'upper-leg'),lower=beam(p,s.hip>40?8.4:10.5,m.plate,m,cast,'shin'),knee=bearing(p,4.9,m);
  const shoe=node(p,'g',{'data-colleague-shoe':true});
  path(shoe,'M-7 -8 Q-3 -12 3 -10 L7 -7 L13 -4 L13 -1 Q3 1 -7 -1Z',m.plate,m.ink,1.5);
  path(shoe,'M-7 -2 Q2 0 13 -2 L12 0 H-7Z',m.rubber);
  path(shoe,'M-2 -8 L5 -6 L8 -4','none',m.edge,1.6);
  return (foot,carrier)=>{
    p.setAttribute('transform',at(foot.x,foot.y));
    const hip={x:(carrier?.x??sign*s.span)-foot.x,y:(carrier?.y??-s.hip)-foot.y},ankle={x:0,y:-8};
    const joint={x:hip.x*.5+5.5,y:(hip.y+ankle.y)*.47};
    upper(hip,joint);lower(joint,ankle);knee(joint);
    shoe.setAttribute('transform','rotate('+round(foot.angle)+' 0 -2)');
  };
}
function wheel(p,sign,m,cast){
  const r=sign>0?14:11,x=sign*(sign>0?20:22);
  p.setAttribute('transform',at(x,-r));
  circle(p,0,0,r,m.rubber,m.ink,1.3);
  circle(p,0,0,r*.76,m.steel,m.ink,1);
  const hub=node(p,'g',{'data-colleague-wheel':'hub'});
  circle(hub,0,0,r*.55,m.glass);
  for(const angle of [0,90,180,270]){
    const g=node(hub,'g',{transform:'rotate('+angle+')'});
    path(g,'M0 -3 L1 -7','none',m.trim,2);
  }
  circle(hub,0,0,2.4,m.trim);
  mountColleaguePart(hub,cast,'wheel',[-r*.72,-r*.72,r*1.44,r*1.44]);
  path(p,'M-7 -6 Q-3 -12 4 -11','none',m.edge,1.4);
  return distance=>hub.setAttribute('transform','rotate('+round(distance/r*180/Math.PI)+')');
}
function cup(p,m){
  const g=node(p,'g',{'data-colleague-cup':'grip',display:'none'});
  path(g,'M-4 -6 Q4 -9 5 -4 Q7 2 -3 5','none',m.ink,3.2);
  path(g,'M-4 -6 Q3 -8 4 -4 Q5 2 -3 4','none','#e6d5ae',1.8);
  path(g,'M-21 -8 Q-12 -11 -3 -8 L-5 6 Q-12 11 -18 6Z',m.ceramic,'#756b59',1.2);
  path(g,'M-18 -5 L-16 4 Q-15 6 -13 6','none','#fbf0d2',2.3);
  ellipse(g,-12,-8,9.4,2.9,'#f5e9d0');ellipse(g,-12,-7.9,6.8,1.6,'#6e5142');
  path(g,'M-18 4 Q-11 7 -6 3','none','#af9470',1);
  return g;
}
function relaxedHand(spec,sign){
  return {x:sign*(spec.shoulder[0]+7),y:spec.shoulder[1]+39};
}

// A side-on, authored arm may foreshorten toward the camera. Keep both
// projected links within their physical radius without forcing a flat-plane
// elbow flip across the robot torso.
function fitElbowGuide(shoulder,wrist,guide,plus,minus){
  const metric=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
  const candidates=[guide,plus,minus].filter(p=>metric(p,shoulder)<=30.00001&&metric(p,wrist)<=30.00001);
  for(const [a,b] of [[shoulder,wrist],[wrist,shoulder]]){
    const d=metric(guide,a);
    if(d>30){const f=30/d,p={x:a.x+(guide.x-a.x)*f,y:a.y+(guide.y-a.y)*f};if(metric(p,b)<=30.00001)candidates.push(p);}
  }
  // An unreachable endpoint retains the original straight-line behavior.
  return candidates.sort((a,b)=>metric(a,guide)-metric(b,guide))[0]??plus;
}
function arm(p,sign,depth,s,m,cast,registration={}){
  const side=sign<0?'left':'right',root=node(p,'g',{'data-colleague-arm':side,'data-colleague-arm-depth':depth});
  // The far socket also recedes spatially into the shell edge. Painter
  // order alone still leaves the old whole socket exposed on thin torsos.
  const start=registration.shoulder??{x:sign*(s.shoulder[0]-(depth==='far'?6:0)),y:s.shoulder[1]};
  const upper=beam(root,11,m.steel,m,cast,'upper-arm'),lower=beam(root,9.5,m.plate,m,cast,'forearm');
  const elbow=bearing(root,5.4,m,side);
  const socket=node(root,'g',{'data-colleague-shoulder':side,transform:at(start.x,start.y)});
  bolt(socket,0,0,6.5,m);
  const grip=node(root,'g',{'data-colleague-grip':side});
  const wrist=node(grip,'g',{transform:'scale('+sign+' 1)'});
  path(wrist,'M-6 -4 L-1 -5 L4 -2 L4 2 L-2 4 L-7 1Z',m.steel,m.ink,1.1);
  const mug=cup(wrist,m);
  // Undo the left palm's mirror so both sides carry unmirrored art between the digits.
  const hatLayer=node(wrist,'g',{'data-colleague-held-layer':side,transform:'scale('+sign+' 1)'});
  const fingers=path(wrist,'',m.plate,m.ink,1.2);
  const thumb=path(wrist,'',m.trim,m.ink,1);
  const rest=registration.rest??relaxedHand(s,sign);
  let last='';
  function set(point=rest,mode='relax',sip=0,bendSide=null,elbowGuide=null){
    const key=[point.x,point.y,mode,sip,bendSide,elbowGuide?.x,elbowGuide?.y].join(',');
    if(key===last)return;last=key;
    const end={x:point.x-sign*3,y:point.y-1};
    const dx=end.x-start.x,dy=end.y-start.y,len=Math.max(.001,Math.hypot(dx,dy));
    const bend=Math.sqrt(Math.max(0,30*30-(len/2)**2)),mx=(start.x+end.x)/2,my=(start.y+end.y)/2;
    const px=dy/len*bend,py=-dx/len*bend;
    const outside=bendSide??(sign*.70*px+py>=0?1:-1);
    // A carried cup is foreshortened toward the viewer, so the visible
    // elbow should hang instead of following the full-extension IK arc.
    // This branch stays continuous as the low cup lifts slightly.
    const joint=mode==='cup'
      ?{x:start.x+sign*(8+6*sip),y:start.y+24-8*sip}
      :elbowGuide?fitElbowGuide(start,end,elbowGuide,{x:mx+px,y:my+py},{x:mx-px,y:my-py})
      :{x:mx+px*outside,y:my+py*outside};
    upper(start,joint);lower(joint,end);elbow(joint);
    grip.setAttribute('transform',at(point.x,point.y));grip.setAttribute('data-grip-mode',mode);
    mug.setAttribute('display',mode==='cup'?'inline':'none');
    if(mode==='cup')mug.setAttribute('transform','rotate('+round(sip*6)+')');
    if(mode==='point'){
      fingers.setAttribute('d','M-4 1 L-4 -3 Q-1 -6 2 -4 L12 -8 Q16 -9 15 -6 L5 -1 L6 1 L3 4 L0 1Z');
      thumb.setAttribute('d','M-4 1 L-1 3 L4 2 L4 5 L0 7 L-5 4Z');
      return;
    }
    const waving=mode==='wave';
    fingers.setAttribute('d',waving?'M-3 2 L-5 -5 L-4 -12 Q-2 -14 0 -11 L1 -5 L4 -10 Q7 -12 7 -8 L5 1 L2 4Z':mode==='hat'?'M-4 -3 Q0 -6 4 -3 L6 -.8 L3 .3 L1 -1 L-3 -1Z':'M-4 -3 Q0 -6 4 -3 L6 1 L4 4 L1 1 L-3 1Z');
    thumb.setAttribute('d',waving?'M-3 3 L-8 -1 L-9 -5 L-7 -6 L-2 -2Z':mode==='hat'?'M-4 1 L0 3.8 L5 1 L5 3.2 L1 6 L-4 4Z':'M-4 1 L0 4 L5 3 L4 6 L0 7 L-5 4Z');
  }
  let lift=0;
  return {set,rest,hatLayer,setLift(value){
    value=round(value);
    if(lift!==value){lift=value;root.setAttribute('transform',at(0,-lift));}
  }};
}

export function mountColleague(parent,design,{service=false,farArm='left',mirrorTorsoPhoto=false,armRegistration={}}={}){
  const s=DESIGNS[design];
  if(!s)throw new Error('Unknown office colleague '+design);
  if(farArm!=='left'&&farArm!=='right')throw new Error('Unknown far arm '+farArm);
  const sideSign=side=>side==='left'?-1:1,nearArm=farArm==='left'?'right':'left';
  const photoKey=design==='spool'&&service?'service-spool':design;
  const g=node(parent,'g',{'data-office-extra':s.walk?'walking':'rolling','data-colleague':design,
    'data-colleague-build':service?'service':'standard'});
  const footing=node(g,'g',{'data-colleague-shadow':'floor','pointer-events':'none'});
  ellipse(footing,0,0,s.walk?26:34,4.8,'#26332f').setAttribute('opacity','.17');
  ellipse(footing,0,0,s.walk?19:29,2.7,'#161f1b').setAttribute('opacity','.24');
  // The two immediate support groups follow the shadow in paint order.
  const supports=[-1,1].map(sign=>node(g,'g',{'data-colleague-support':sign<0?'far':'near'}));
  const m=materials(node(g,'defs'),'office-cast-'+(++serial)+'-',s);
  const support=supports.map((p,i)=>s.walk?leg(p,i?1:-1,s,m,photoKey):wheel(p,i?1:-1,m,photoKey));
  const body=node(g,'g',{'data-colleague-body':design});
  if(!s.walk)path(body,'M-29 -36 Q-4 -42 28 -35 L33 -23 Q14 -11 -12 -17 L-32 -25Z',m.steel,m.ink,2);
  // Keep the far socket, links, hand and carried items behind the shell.
  // The near arm is painted after it so palm-to-prop contacts stay visible.
  const arms={[farArm]:arm(body,sideSign(farArm),'far',s,m,photoKey,armRegistration[farArm])};
  const stow=node(body,'g',{'data-colleague-stow':'hip'});
  const torso=node(body,'g',{'data-colleague-torso':design}),head=node(body,'g',{'data-colleague-head':design});
  if(s.walk){
    // A visible hip carrier connects the narrow shell to both thigh bearings.
    const y=-s.hip;
    path(torso,'M-7 '+(y-8)+' L7 '+(y-8)+' L9 '+(y+1)+' L-8 '+(y+1)+'Z',m.rubber,m.ink,1.2);
    path(torso,'M'+(-s.span-3)+' '+(y-2)+' Q0 '+(y-7)+' '+(s.span+3)+' '+(y-2)+' L'+s.span+' '+(y+4)+' H'+(-s.span)+'Z',m.steel,m.ink,1.4);
    path(torso,'M'+(-s.span+4)+' '+(y+1)+' H'+(s.span-4)+' L'+(s.span-6)+' '+(y+4)+' H'+(-s.span+6)+'Z',m.gasket);
    for(const sign of [-1,1]){
      circle(torso,sign*s.span,y,4.7,m.rim);
      bolt(torso,sign*s.span,y,3.7,m);
    }
  }
  const torsoInk=node(torso,'g'),headInk=node(head,'g');
  if(design==='lark')lark(torsoInk,headInk,m);else if(design==='spool')spool(torsoInk,headInk,m,service);else pip(torsoInk,headInk,m);
  const bodyBox={lark:[-23,-125,47,82],spool:[-35,-104,70,73],pip:[-27,-107,54,73],'service-spool':[-35,-106,70,75]}[photoKey];
  const headBox={lark:[-31,-161,64,43],spool:[-35,-137,71,42],pip:[-29,-147,61,49],'service-spool':[-35,-155,71,59]}[photoKey];
  const torsoPlate=mirrorTorsoPhoto?node(torso,'g',{transform:'scale(-1 1)','data-colleague-torso-facing':'right'}):torso;
  mountColleaguePart(torsoPlate,photoKey,'torso',bodyBox,torsoInk);
  mountColleaguePart(head,photoKey,'head',headBox,headInk);
  arms[nearArm]=arm(body,sideSign(nearArm),'near',s,m,photoKey,armRegistration[nearArm]);
  let previous='',bodyOffsetY=0;
  function drive(x,from,to,scale,lean=0){
    const key=[x,from,to,scale,lean].join(',');
    if(key===previous)return;previous=key;
    if(!s.walk){
      for(const turn of support)turn(x/scale);
      body.setAttribute('transform','rotate('+round(lean)+')');
      return;
    }
    const gait=colleagueGait(design,x,from,to,scale);
    // Match the rounded visible transform when solving each leg back from its
    // unchanged sole location to the hip bearing on the moving carrier.
    const angle=round(lean),radians=angle*Math.PI/180,cos=Math.cos(radians),sin=Math.sin(radians);
    bodyOffsetY=round(gait.bob)||0;
    body.setAttribute('transform',at(0,bodyOffsetY)+' rotate('+angle+')');
    gait.feet.forEach((foot,i)=>{
      const side=i===0?-s.span:s.span;
      support[i](foot,{x:side*cos+s.hip*sin,y:bodyOffsetY+side*sin-s.hip*cos});
    });
  }
  const requested={left:[],right:[]};
  let baseTilt=0,paintedTilt=null;
  const restHand=side=>Object.hasOwn(arms,side)?{...arms[side].rest}:undefined;
  function paintTilt(value){
    const angle=round(value??baseTilt);
    if(angle===paintedTilt)return;paintedTilt=angle;
    head.setAttribute('transform','rotate('+angle+' 0 '+s.neck+')');
  }
  const crown={lark:{x:4,y:-159},spool:{x:-2,y:-134},pip:{x:-1,y:-144}}[design];
  const wardrobe=createColleagueWardrobe({design,geometry:{shoulder:s.shoulder,hip:s.hip,neck:s.neck,crown},
    stow,head,handLayers:{left:arms.left.hatLayer,right:arms.right.hatLayer},restHand,
    driveHand:(side,point,mode)=>arms[side].set(point,mode),
    restoreHand:side=>arms[side].set(...requested[side]),tiltHead:paintTilt});
  drive(0,0,0,1);arms.left.set();arms.right.set();paintTilt(0);
  // Dance owns a new stage actor. Hip carriers follow the shell; shoe targets
  // remain in floor space. The roller keeps both tires down as its shell sways.
  function dance(frame){
    const {lean,bob,leftLift,rightLift,headTilt}=frame;
    body.setAttribute('transform',at(0,bob)+' rotate('+round(lean)+' 0 '+(-s.hip)+')');
    if(s.walk){
      const radians=lean*Math.PI/180;
      for(const [i,foot] of frame.feet.entries()){
        const side=i===0?-s.span:s.span;
        support[i](foot,{x:side*Math.cos(radians),y:-s.hip+bob+side*Math.sin(radians)});
      }
    }else{
      support[0](frame.wheels[0]);support[1](frame.wheels[1]);
    }
    for(const [side,sign] of [['left',-1],['right',1]]){
      const target=frame[side];
      arms[side].setLift(sign<0?leftLift:rightLift);
      arms[side].set({x:sign*s.shoulder[0]+target.x,y:s.shoulder[1]+target.y},target.mode,0,sign);
    }
    paintTilt(headTilt);
  }
  return {g,head,walking:s.walk,mouthY:s.mouth,drive,restHand,dance,bodyYOffset:()=>bodyOffsetY,
    arm(side,...args){requested[side]=args;arms[side].set(...args);},
    tiltHead(angle){baseTilt=angle;paintTilt(angle);},
    countryHat(options){
      const freeHands=(options.freeHands??[]).filter(side=>Object.hasOwn(requested,side)
        &&(!requested[side][1]||requested[side][1]==='relax'));
      return wardrobe.update({...options,freeHands,baseTilt});
    },
    clearCountryHat:wardrobe.clear};
}
