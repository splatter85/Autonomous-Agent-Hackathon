// Original AV20 courier designs. World coordinates use the photographed 1536 x 865 scene.
// This module only samples a presentation. It never creates or acknowledges a receipt.
import {mountCourierPhoto} from "./courier-photoreal.mjs";
import {BACKGROUND_COLLEAGUE_SCALE as CAST_SCALE,OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
export const COURIER_VARIANTS = Object.freeze({
  bolt: Object.freeze({normal:'Neat loading', 'funny-a':'Dealer slide', 'funny-b':'Impatient double tap'}),
  reginald: Object.freeze({normal:'Two-handed insertion and nod', 'funny-a':'Straighten the sheet', 'funny-b':'Wipe the feeder'}),
  tank: Object.freeze({normal:'Firm insertion', 'funny-a':'A very heavy sheet', 'funny-b':'Delicate two-finger grip'}),
  zip: Object.freeze({normal:'Rookie trot', 'funny-a':'Stumble and catch', 'funny-b':'Forgot the delivery'})
});
export const COURIER_DURATION_MS = 8200;
export const COURIER_GEOMETRY = Object.freeze({
  entryX:-106, standX:87, groundY:OFFICE_AISLE_FLOOR_Y, feederX:167, feederY:495,
  sheetLength:54, gripOffset:44, edgeX:4.5, edgeY:11.5
});
const SPECS = {
  bolt: {hip:34, shoulder:63, head:84, width:1, leg:6.4, arm:5, steps:8, lift:8, carry:48, body:'#df9245',lit:'#ffe4a4',dark:'#80462c',steel:'#839a9a', eye:'#aaf8d9'},
  reginald: {hip:48, shoulder:88, head:109, width:.85, leg:4, arm:3.8, steps:6, lift:7, carry:64, body:'#425e66',lit:'#b9cec4',dark:'#20353a',steel:'#a99972',eye:'#ffe7a0'},
  tank: {hip:36, shoulder:73, head:94, width:1.20, leg:9.3, arm:8.4, steps:8, lift:8, carry:57, body:'#718b62',lit:'#d0d4ae',dark:'#374a42',steel:'#7a8780',eye:'#ffc174'},
  zip: {hip:29, shoulder:55, head:73, width:.85, leg:4.3, arm:3.7, steps:10, lift:10, carry:44, body:'#4d9f9e',lit:'#b3ead6',dark:'#285a63',steel:'#a3b3a8',eye:'#c3fff4'}
};
const clamp = value => Math.max(0, Math.min(1,value));
const lerp = (a,b,t) => a+(b-a)*t;
const smooth = x => {const t=clamp(x); return t*t*(3-2*t);};
const range = (t,a,b) => clamp((t-a)/(b-a));
const ease = (t,a,b) => smooth(range(t,a,b));
const pulse = (t,a,b) => Math.sin(Math.PI*range(t,a,b))**2;
const bell = (t,a,b,c,d) => ease(t,a,b)*(1-ease(t,c,d));
function seededRolls(seed) {
  let h=2166136261;
  for(const c of String(seed)) h=Math.imul(h^c.charCodeAt(0),16777619);
  return () => { h=(h+0x6d2b79f5)|0; let v=Math.imul(h^(h>>>15),h|1); v^=v+Math.imul(v^(v>>>7),v|61); return ((v^(v>>>14))>>>0)/4294967296; };
}
export function chooseCourier({seed=0,previous=null,allowComedy=true,weights=[.8,.1,.1]}={}) {
  const random=seededRolls(seed);
  const eligible=Object.keys(SPECS).filter(name=>name!==(previous?.courier??previous));
  const courier=eligible[Math.floor(random()*eligible.length)];
  const variants=Object.keys(COURIER_VARIANTS[courier]);
  const usable=variants.map((_,i)=>Number.isFinite(weights[i])&&weights[i]>0?weights[i]:0);
  const total=usable.reduce((a,b)=>a+b,0), ticket=random()*total;
  const variant=!allowComedy||!total||ticket<usable[0]?'normal':ticket<usable[0]+usable[1]?'funny-a':'funny-b';
  return {courier,variant};
}
function local(x,y,origin,angle=0) {
  const r=angle*Math.PI/180, cos=Math.cos(r),sin=Math.sin(r);
  return {x:origin.x+x*cos-y*sin,y:origin.y+x*sin+y*cos};
}
function mix(a,b,t) {return {x:lerp(a.x,b.x,t),y:lerp(a.y,b.y,t)};}

// Alternating world-space landing positions. During a stance the foot is stationary,
// including the last short step that puts both feet under the courier at the counter.
function walk(from,to,count,progress,spec,ground) {
  const q=clamp(progress)*count, index=Math.min(count-1,Math.floor(q)), f=clamp(q-index);
  const direction=Math.sign(to-from)||1;
  const pos=(i,foot)=>{
    const stance=(foot===0?-5:5)*CAST_SCALE;
    if(i<0) return from+stance;
    if(i>=count-2) return to+stance;
    return lerp(from,to,(i+1.45)/count)+stance;
  };
  const feet=[0,1].map(foot=>{
    const moving=index%2===foot, previous=moving?index-2:index-1;
    const x=moving?lerp(pos(previous,foot),pos(index,foot),smooth(f)):pos(previous,foot);
    const arc=moving?Math.sin(Math.PI*f)**2:0;
    return {x,y:ground-(foot===0?3:0)-spec.lift*CAST_SCALE*arc,planted:!moving||f===0||f===1,angle:direction*(moving?-11*Math.sin(2*Math.PI*f):0)};
  });
  return {x:lerp(from,to,progress),feet,bob:Math.sin(Math.PI*f)**2,step:index+(f===1?1:0)};
}
function pathAt(t,spec,g,forgot) {
  const segments=[[0,.27,g.entryX,g.standX,spec.steps]];
  if(forgot) segments.push([.296,.367,g.standX,g.standX-39,2],[.405,.485,g.standX-39,g.standX,2]);
  segments.push([.765,1,g.standX,g.entryX,spec.steps]);
  let done=0, last;
  for(const [a,b,from,to,count] of segments) {
    const p=range(t,a,b), motion=walk(from,to,count,smooth(p),spec,g.groundY);
    if(t<=b) return {...motion,stepIndex:done+motion.step};
    done+=count; last=motion;
  }
  return {...last,stepIndex:done};
}
function performanceAt(courier,variant,t) {
  const a=variant==='funny-a', b=variant==='funny-b';
  const pose={lean:0,head:0,tilt:0,dx:0,dy:0,bend:0,stretch:0,look:1,
    tap:0,wipe:0,cloth:false,delicate:0,depart:0,beat:'steady'};
  const act=(name,lo,hi)=>{if(t>=lo&&t<hi)pose.beat=name;};
  if(courier==='bolt') {
    if(a) {
      // Deck-dealer flourish: cock the wrist inward, then skim the sheet flat.
      const wind=pulse(t,.31,.47); pose.tilt=-22*wind;pose.dx=-12*wind;
      pose.lean=-8*wind+8*pulse(t,.48,.60);pose.stretch=8*pulse(t,.48,.58);
      act('square-the-deck',.31,.47);act('dealer-slide',.47,.60);
    } else if(b) {
      pose.tap=pulse(t,.632,.675)+pulse(t,.685,.728);
      pose.lean=10*bell(t,.62,.646,.711,.75);pose.head=5*pose.tap;act('double-tap',.632,.729);
    }
  } else if(courier==='reginald') {
    pose.head+=11*pulse(t,.667,.756);
    if(a) {
      const h=range(t,.28,.50),wave=Math.sin(5*Math.PI*h)*Math.sin(Math.PI*h)**2;
      pose.tilt=13*wave;pose.dx=4*wave;pose.head=-6*wave;act('straighten',.28,.50);
    } else if(b) {
      pose.wipe=bell(t,.28,.345,.445,.49);pose.cloth=t>=.297&&t<.475;
      pose.lean=7*pose.wipe;pose.head=6*pose.wipe;act('draw-cloth',.28,.345);
      act('wipe-feeder',.345,.445);act('stow-cloth',.445,.49);
    }
    if(pose.beat==='steady') act('courteous-nod',.667,.756);
  } else if(courier==='tank') {
    if(a) {
      const load=bell(t,.19,.30,.45,.53), heave=pulse(t,.319,.392)+.75*pulse(t,.397,.47);
      pose.bend=9*load;pose.lean=10*load-17*heave;pose.dy=9*load-20*heave;
      pose.dx=-8*load+5*heave;pose.tilt=12*load-13*heave;pose.head=8*load;
      act('brace',.19,.319);act('heave-light-sheet',.319,.47);
    } else if(b) {
      pose.delicate=bell(t,.345,.46,.62,.68);pose.lean=-6*pulse(t,.30,.40);
      pose.head=8*pulse(t,.345,.49);act('oversized-grip',.29,.365);act('two-finger-pinch',.365,.62);
    }
  } else if(courier==='zip') {
    if(a) {
      const trip=pulse(t,.15,.231),catching=pulse(t,.21,.29);
      pose.lean=22*trip-15*catching;pose.bend=8*trip;pose.tilt=27*trip-17*catching;
      pose.dy=-15*trip+5*catching;pose.dx=7*trip;pose.head=-12*catching;
      act('stumble',.15,.215);act('catch-the-sheet',.215,.295);
    } else if(b) {
      pose.depart=bell(t,.279,.321,.382,.43);
      pose.look=1-2*pose.depart;pose.head=-12*pose.depart+10*pulse(t,.36,.414);
      act('leave-with-sheet',.296,.367);act('notice-sheet',.367,.405);act('return-to-feeder',.405,.485);
    }
  }
  return pose;
}
export function courierFrame({courier,variant='normal',progress=0,geometry=COURIER_GEOMETRY,reducedMotion=false}={}) {
  const spec=SPECS[courier];
  if(!spec||!Object.hasOwn(COURIER_VARIANTS[courier],variant))throw new RangeError('Unknown courier choreography');
  const t=clamp(Number.isFinite(progress)?progress:0), g=geometry;
  if(reducedMotion)variant='normal';
  const motion=reducedMotion?{...walk(g.standX,g.standX,2,0,spec,g.groundY),stepIndex:0}:pathAt(t,spec,g,courier==='zip'&&variant==='funny-b');
  const pose=performanceAt(courier,variant,t);
  if(reducedMotion) {pose.head=0;pose.beat='steady';}
  const turn=reducedMotion?0:ease(t,.717,.765);
  const facing=Math.cos(Math.PI*turn)*(1-.48*pose.depart);
  const shoulderSpread=spec.width*(courier==='tank'?16:10)*CAST_SCALE;
  const bob=reducedMotion?0:motion.bob*(courier==='tank'?2.4:3.2)*CAST_SCALE;
  const hip={x:motion.x,y:g.groundY-(spec.hip-pose.bend)*CAST_SCALE-bob};
  const lean=pose.lean+(reducedMotion?0:3*bell(t,.01,.05,.20,.27)-4*bell(t,.765,.81,.94,.99));
  const shoulderWidth=1-.18*Math.sin(Math.PI*turn)-.16*pose.depart;
  const torsoPoint=(x,y)=>local(x*shoulderWidth,y,hip,lean);
  const shoulders=[torsoPoint(-shoulderSpread,(spec.hip-spec.shoulder)*CAST_SCALE),torsoPoint(shoulderSpread,(spec.hip-spec.shoulder+1.8)*CAST_SCALE)];
  const body={hip,shoulders,head:torsoPoint(0,(spec.hip-spec.head)*CAST_SCALE),lean,headAngle:lean+pose.head,facing,turn,look:pose.look,hips:[torsoPoint(-5*CAST_SCALE,0),torsoPoint(5*CAST_SCALE,CAST_SCALE)]};

  const insertionStart=courier==='bolt'&&variant==='funny-a'?.488:.492;
  const insertionBase=ease(t,insertionStart,.58);
  const insertion=courier==='bolt'&&variant==='funny-a'?insertionBase**2.4:insertionBase;
  const feed=ease(t,.62,.71);
  const tipAtCarry={x:motion.x+50+pose.dx,y:g.groundY-(spec.carry-pose.dy)*CAST_SCALE-bob};
  const entry={x:g.feederX,y:g.feederY};
  const tip=mix(tipAtCarry,entry,insertion);
  tip.x+=(g.sheetLength+2*g.edgeX+1)*feed;
  const angle=lerp(-13+pose.tilt,0,insertion);
  const owner=t<.62?'courier':t<.71?'rollers':'intake';
  const nearGrip=local(-g.gripOffset+.65*g.edgeX,.65*g.edgeY,tip,angle);
  const farGrip=local(-g.gripOffset-.65*g.edgeX,-.65*g.edgeY,tip,angle);
  const palmRest=i=>({x:shoulders[i].x+(i?3:-3)*facing,y:shoulders[i].y+(courier==='reginald'?35:25)*CAST_SCALE});
  const withdrawal=ease(t,.62,.695);
  // Pinch points stop at the lip on release. The rollers alone own subsequent travel.
  const releaseGrip=i=>local(-g.gripOffset+(i?.65:-.65)*g.edgeX,(i?.65:-.65)*g.edgeY,entry);
  const hands=[farGrip,nearGrip].map((grip,i)=>{
    let h=t<.62?grip:mix(releaseGrip(i),palmRest(i),withdrawal);
    let pinch=owner==='courier';
    if(courier==='reginald'&&variant==='funny-b'&&i===1&&t>=.272&&t<.492){
      const pocket=torsoPoint(5*CAST_SCALE,-30*CAST_SCALE);
      const polishing={x:g.feederX-7+5*Math.sin(range(t,.345,.44)*4*Math.PI),y:g.feederY-8+3*Math.sin(range(t,.345,.44)*4*Math.PI)};
      const outOfPocket=bell(t,.305,.345,.44,.467);
      h=mix(h,mix(pocket,polishing,outOfPocket),bell(t,.272,.295,.475,.492));
      pinch=false;
    }
    if(courier==='zip'&&variant==='funny-a'&&i===1){
      const slip=pulse(t,.167,.251);
      h={x:h.x-8*slip,y:h.y+13*slip};
      pinch=pinch&&slip<.025;
    }
    if(courier==='bolt'&&variant==='funny-b'&&i===1&&t>=.62&&t<.755) {
      const ready=bell(t,.62,.638,.716,.755);
      // The outer guide, 24 px left of the nip, lies within Bolt's bent-arm reach.
      h=mix(h,{x:g.feederX-24,y:g.feederY-20+11*pose.tap},ready);
    }
    if(t>.765&&!reducedMotion) {
      const stride=motion.feet[1-i].x-motion.x-(i?-5:5)*CAST_SCALE;
      h={x:h.x+Math.max(-10,Math.min(10,stride*.65)),y:h.y-3*motion.bob};
    }
    return {...h,pinch,delicate:i===1?pose.delicate:0};
  });
  const phase=t<.27?'entry':t<insertionStart?'carry':t<.58?'insert':t<.62?'contact':t<.71?'release':t<.765?'turn':'exit';
  return {scale:CAST_SCALE,courier,variant,phase,beat:pose.beat,progress:t,body,feet:motion.feet,hands,
    paper:{owner,tip,angle,visible:owner!=='intake',feed,nearGrip,farGrip},
    cloth:pose.cloth,clothProgress:bell(t,.297,.316,.461,.475),contact:t>=.58&&t<.62,gripped:t>=.58,released:t>=.62,
    stepIndex:motion.stepIndex,reaction:t>=.22&&t<.63,visible:t<1&&(!reducedMotion||t>=.05&&t<.84)};
}

const SVG='http://www.w3.org/2000/svg';
function node(parent,tag,attrs={}) {
  const e=parent.ownerDocument.createElementNS(SVG,tag);
  for(const [key,value] of Object.entries(attrs))e.setAttribute(key,String(value));
  parent.append(e);return e;
}
const path=(p,d,fill,stroke,width=1)=>node(p,'path',{d,fill,stroke:stroke??'none','stroke-width':stroke==='#53645c'?width*.72:width,'stroke-linecap':'round','stroke-linejoin':'round'});
const circle=(p,x,y,r,fill,stroke='none',sw=1)=>node(p,'circle',{cx:x,cy:y,r,fill,stroke,'stroke-width':stroke==='#53645c'?sw*.72:sw});
const rect=(p,x,y,w,h,rx,fill,stroke='none',sw=1)=>node(p,'rect',{x,y,width:w,height:h,rx,fill,stroke,'stroke-width':stroke==='#53645c'?sw*.72:sw});
function paint(defs,id,colors,vertical=false) {
  const ramp=node(defs,'linearGradient',{id,x1:'0%',x2:vertical?'12%':'100%',y1:'0%',y2:vertical?'100%':'35%'});
  colors.forEach(([offset,color])=>node(ramp,'stop',{offset,'stop-color':color}));
  return 'url(#'+id+')';
}
function enamel(defs,id,s) {
  const ramp=node(defs,'radialGradient',{id,cx:'28%',cy:'15%',r:'92%'});
  [['0%',s.lit],['20%',s.lit],['48%',s.body],['78%',s.body],['100%',s.dark]].forEach(([offset,color])=>node(ramp,'stop',{offset,'stop-color':color}));
  return 'url(#'+id+')';
}
function fasteners(p,points) {
  for(const [x,y] of points){circle(p,x,y,1.75,'#53605a','#e3dec6',.55);path(p,'M'+(x-1)+' '+(y+.4)+'l2 -.8','none','#222c2d',.55);}
}
function vent(p,x,y,width,count) {
  for(let i=0;i<count;i++){path(p,'M'+x+' '+(y+i*3.3)+' h'+width,'none','#283431',1.7);path(p,'M'+x+' '+(y+i*3.3+.9)+' h'+width,'none','#ebead0',.55);}
}
function makeHull(p,c,m) {
  // Geometry is distinct in both outline and construction: cast toolbox, tailored
  // tailcoat, hydraulic yoke and spring-loaded messenger.
  if(c==='bolt'){
    path(p,'M-16 -38 L12 -39 L20 -32 L18 -7 L10 2 L-15 -1 L-21 -9 L-21 -29Z',m.shell,m.edge,1.5);
    path(p,'M-21 -28 L-15 -33 L-13 -8 L-8 -2 L-15 -1 L-21 -9Z',m.dark);
    path(p,'M-15 -35 L12 -36 L18 -31 H-11Z',m.shine);
    path(p,'M-11 -31 H16 M-14 -28 V-10 L-10 -5 H11','none',m.light,.85);
    path(p,'M-14 -7 L-8 -2 L10 -.2 L17 -8 L13 -8 L9 -5 H-10Z',m.shade);
    rect(p,-9,-28,24,17,2.5,m.trim,m.edge,1);
    rect(p,-7,-26,20,13,1.7,'#304241','#74543e',.8);
    path(p,'M-4 -22 H2 M-4 -19 H1','none','#b5b492',1.05);
    circle(p,8,-20,3.8,'#282e2a','#c8945f',1.05);
    path(p,'M5.9 -20.4 A2.2 2.2 0 0 1 9.6 -21.8 M8 -20 L9.2 -21.5','none','#ffde99',.72);
    path(p,'M-2 -8 H5 L7 -6 H-4Z',m.metal,m.edge,.65);
    fasteners(p,[[-15,-29],[15,-28],[-12,-7],[13,-8]]);
  } else if(c==='reginald'){
    path(p,'M-12 -45 L-3 -47 L10 -43 L11 -34 L6 -12 L7 2 L-1 -1 L-9 8 L-10 -13 L-15 -34Z',m.shell,m.edge,1.2);
    path(p,'M-12 -44 L-10 -38 L-10 -13 L-6 -3 L-9 6 L-10 -12 L-15 -34Z',m.dark);
    path(p,'M6 -13 L7 2 L-1 -1 L-9 7 L-7 -7 L2 -6Z',m.shade);
    path(p,'M-7 -42 L2 -44 L7 -42 L2 -17Z','#dbd6b9',m.edge,.85);
    path(p,'M-12 -42 L-6 -44 L1 -20 L-6 -25 L-5 -29 L-10 -32Z',m.trim,m.edge,.65);
    path(p,'M7 -42 L11 -39 L8 -30 L4 -29 L6 -26 L0 -18Z',m.trim,m.edge,.65);
    path(p,'M-9 -39 L-6 -33 M8 -40 L9 -39 L7 -33','none','#f9e7b5',.8);
    path(p,'M-3 -39 L0 -37 L5 -40 L5 -35 L1 -36 L-3 -34Z','#8f4e45','#402e2d',.7);
    path(p,'M-7 -11 l13 -1','none',m.light,.8);
    circle(p,1,-15,1.3,'#d6b177','#473c30',.5);circle(p,1,-9,1.05,'#d6b177','#473c30',.45);
    path(p,'M6 -33 l3 -1 -.7 3Z','#f4eed8');
  } else if(c==='tank'){
    path(p,'M-25 -44 L-15 -49 L12 -48 L24 -41 L27 -29 L21 -14 L14 -8 L13 1 L-16 0 L-22 -12 L-28 -23Z',m.shell,m.edge,1.7);
    path(p,'M-25 -40 L-20 -33 L-19 -17 L-12 -9 L-16 -1 L-22 -12 L-28 -23Z',m.dark);
    path(p,'M-23 -43 L-15 -47 L11 -46 L19 -42 L14 -42 L10 -44 L-12 -45Z',m.shine);
    path(p,'M-26 -39 L-18 -45 L16 -45 L24 -39 L20 -33 H-20Z',m.trim,m.edge,1.25);
    path(p,'M-22 -39 L-17 -43 H17 L21 -39 L18 -36 H-17Z','#525744',m.edge,.85);
    path(p,'M-17 -41 H-10 L-13 -37 H-20Z M-7 -41 H0 L-3 -37 H-10Z M3 -41 H10 L7 -37 H0Z M13 -41 H17 L15 -37 H10Z','#e6c383');
    rect(p,-16,-30,30,15,2,'#34423b',m.edge);
    path(p,'M-14 -28 H12','none','#d8d6b4',.65);
    vent(p,-12,-26,17,3);circle(p,10,-23,2.6,'#65472f','#a78c66',.7);circle(p,10,-23,1.25,'#ffc467');
    path(p,'M-16 -11 L15 -12 L12 -3 H-13Z',m.metal,m.edge,.9);fasteners(p,[[-21,-30],[19,-29],[-12,-8],[10,-8]]);
  } else {
    path(p,'M-16 -31 Q-7 -38 6 -34 Q17 -31 17 -22 Q18 -12 6 -4 L1 1 L-9 -3 Q-16 -7 -19 -19Z',m.shell,m.edge,1.25);
    path(p,'M-16 -29 Q-15 -13 -5 -8 Q3 -4 12 -9 Q7 -2 1 1 L-9 -3 Q-18 -8 -19 -19Z',m.shade);
    path(p,'M-16 -25 Q-8 -33 4 -32 Q10 -32 13 -28 Q4 -29 -9 -21Z',m.shine);
    path(p,'M-14 -14 Q0 -20 15 -21 L14 -16 Q-1 -15 -12 -9Z',m.trim,m.edge,.75);
    path(p,'M-11 -13 Q-2 -16 12 -19','none','#fff1ce',.7);
    rect(p,-3.8,-18,7.2,6.8,1.8,'#bd9a62',m.edge,.75);
    path(p,'M-2.3 -16 H1.4 V-13 H-2.3Z','#614942');
    path(p,'M-17 -27 Q-24 -26 -22 -13 L-18 -8 L-13 -13Z','#8d4e3d',m.edge,.9);
    path(p,'M-19 -26 Q-24 -23 -22 -18 L-16 -16 L-15 -21Z','#c17755',m.edge,.6);
    path(p,'M-21 -22 L-17 -20','none','#ecc199',.8);
    circle(p,7,-25,2.2,'#41675c','#a1c7a5',.65);circle(p,7,-25,.95,'#e1f1bd');
  }
}
function makeHead(p,c,m) {
  let lens;
  if(c==='bolt') {
    path(p,'M-17 -12 L-12 -17 L11 -17 L19 -11 L20 7 L13 14 L-15 13 L-19 6Z',m.shell,m.edge,1.3);
    path(p,'M-17 -12 L-11 -10 L-11 9 L-7 13 H-15 L-19 6Z',m.dark);
    path(p,'M-16 -13 L-11 -17 H10 L16 -12Z',m.shine);
    path(p,'M-9 10 L14 9 L18 5 L19 7 L13 13 L-9 12Z',m.shade);
    rect(p,-15,-9,31,17,3.2,m.trim,m.edge,1.2);
    rect(p,-12,-7,26,12,2.5,m.glass,'#243836',.9);
    path(p,'M-10 -6 H11 M-9 -5 L-10 -.5','none','#a5cabe',.62);
    lens=node(p,'g');
    for(const x of [-7,4]){
      rect(lens,x,-4,7,4.5,1,'#4d8d77');
      rect(lens,x+.7,-3.5,5.4,2.7,.6,m.eye);
      path(lens,'M'+(x+1.6)+' -3.3 h2.8','none','#f2ffe0',.65);
    }
    vent(p,-4,8.9,12,1);circle(p,-17,-1,4,m.metal,m.edge);circle(p,-17,-1,1.5,m.dark);
    path(p,'M-11 -17 v-5 h9 v5','none',m.edge,2.1);fasteners(p,[[13,9],[-12,9]]);
  } else if(c==='reginald') {
    path(p,'M-9 -13 L-7 -18 L6 -19 L12 -15 L14 -6 L11 6 L6 14 L0 16 L-8 10 L-12 -3Z',m.trim,m.edge,1.2);
    path(p,'M-11 -8 L-7 -5 L-6 7 L0 13 L5 13 L0 16 L-8 10 L-12 -3Z',m.shade);
    path(p,'M-9 -15 L-10 -23 Q-3 -26 6 -24 L9 -17 L14 -16 L14 -13 L-13 -11 L-15 -13Z',m.shell,m.edge,1.05);
    path(p,'M-8 -22 Q-3 -25 5 -23 L7 -21 Q-2 -22 -8 -20Z',m.shine);
    path(p,'M-9 -18 L8 -19 L9 -17 L-9 -16Z','#b9a578');
    path(p,'M-12 -13 L12 -15','none',m.light,.75);
    path(p,'M-7 -6 Q-2 -10 4 -5 L9 -7 L11 -3 L8 0 L3 -1 Q-4 3 -8 -1Z',m.glass,m.dark,.9);
    lens=node(p,'g');circle(lens,-3,-3,1.6,m.eye);circle(lens,6,-3.8,1.6,m.eye);
    circle(p,6,-3.9,4.5,'none','#b3844b',1.2);
    path(p,'M3.1 -6 Q5 -8 7.7 -7.4 M10 -4 Q15 4 10 9','none','#efd19c',.75);
    path(p,'M0 5 L6 4 M-2 9 Q2 11 6 9','none',m.edge,.9);
    path(p,'M-6 4 L-4 7','none','#faebc9',.65);circle(p,-8,-.5,1.8,m.metal,m.edge,.65);
  } else if(c==='tank') {
    path(p,'M-21 -12 L-14 -20 L7 -21 L18 -17 L23 -10 L23 5 L13 13 L-15 12 L-22 4Z',m.shell,m.edge,1.55);
    path(p,'M-21 -12 L-16 -9 L-16 3 L-11 11 L-15 12 L-22 4Z',m.dark);
    path(p,'M-21 -11 L-14 -18 L7 -19 L19 -14 L22 -9 L12 -9 L8 -12 L-13 -12Z',m.trim,m.edge,.8);
    path(p,'M-13 -16 L-12 -18 L6 -19 L15 -16 L13 -15 L6 -17Z',m.shine);
    path(p,'M-6 -17 H5 L9 -12 H-10Z','#e2c383','#766343',.5);
    rect(p,-15,-8,34,12,2.5,m.glass,m.edge,1.2);
    path(p,'M-13 -6 H16','none','#a0ad93',.65);
    lens=node(p,'g');
    for(const [x,w] of [[-10,9],[6,7]]){
      rect(lens,x,-5,w,4.5,1,'#9c6632');
      rect(lens,x+.7,-4.5,w-1.4,2.8,.7,m.eye);
      path(lens,'M'+(x+1.5)+' -4.1 h'+(w-3),'none','#ffe4a5',.6);
    }
    path(p,'M-10 8 H12 L8 12 H-6Z',m.metal,m.edge,.8);
    path(p,'M-4 9 H6','none','#394a42',.8);
    circle(p,-20,-1,5,m.dark,m.edge);circle(p,-20,-1,2.65,m.trim,m.edge,.55);
    circle(p,-20,-1,1,'#ddae70');circle(p,18,6,1.65,m.metal,m.edge,.5);
  } else {
    path(p,'M-11 -10 Q-20 -15 -25 -27 Q-16 -25 -7 -18Z',m.shell,m.edge,.9);
    path(p,'M-23 -25 Q-15 -22 -10 -17','none',m.light,.85);
    path(p,'M-5 -12 Q-9 -24 -6 -29 Q1 -22 2 -15Z',m.trim,m.edge,.9);
    path(p,'M-6 -26 Q-4 -23 -3 -20','none','#ffedc6',.65);
    path(p,'M-17 -11 Q-9 -20 5 -17 Q19 -15 21 -3 Q22 7 13 13 Q2 18 -10 12 Q-19 7 -19 -1Z',m.shell,m.edge,1.2);
    path(p,'M-17 -8 Q-14 7 -4 11 Q5 14 14 10 Q9 14 2 14 Q-12 15 -17.5 5 Q-20 -1 -17 -8Z',m.shade);
    path(p,'M-14 -11 Q1 -20 13 -10 Q0 -12 -11 -5Z',m.shine);
    path(p,'M-10 -13 Q0 -17 9 -13','none','#e8f7dc',.65);
    path(p,'M-12 -4 Q2 -10 17 -7 Q21 3 13 8 Q0 13 -10 7 Q-15 3 -12 -4Z',m.trim,m.edge,.8);
    path(p,'M-10 -3 Q2 -8 16 -5 Q18 3 11 7 Q0 10 -8 6 Q-12 3 -10 -3Z',m.glass,m.dark,.85);
    path(p,'M-7 -3 Q2 -6 12 -5','none','#9ac7bd',.63);
    lens=node(p,'g');path(lens,'M-7 1 q2 -5 5 -2 M5 -1 q3 -5 6 -2','none',m.eye,1.8);
    circle(p,-16,1,4.5,m.trim,m.edge,.8);circle(p,-16,1,1.8,'#dfb68b');
    path(p,'M4 11 Q9 12 11 9','none',m.edge,.9);
  }
  return lens;
}
function makeSegment(p,width,m,far) {
  // A rotating telescopic strut: the shaft scales only along its axis.
  const g=node(p,'g'),shaft=node(g,'g');
  path(shaft,'M0 0 H1','none',far?m.dark:m.edge,width+1.2);
  path(shaft,'M0 0 H1','none',far?m.metal:m.trim,width);
  path(shaft,'M.12 -1 H.78','none',far?m.trim:m.light,.95);
  path(shaft,'M.17 .7 H.59','none',far?m.dark:m.metal,width*.40);
  path(shaft,'M.64 0 H.79','none',far?m.dark:m.metal,width+1.15);
  for(const line of shaft.children)line.setAttribute('stroke-linecap','butt');
  circle(g,0,0,width*.72,m.dark,m.edge,.6);
  circle(g,0,0,width*.57,m.metal);circle(g,0,0,width*.32,m.dark);
  circle(g,-width*.08,-width*.12,width*.22,m.metal);circle(g,-width*.16,-width*.22,width*.09,m.light);
  return {g,shaft};
}
function segmentPose(link,a,b) {
  const dx=b.x-a.x,dy=b.y-a.y;
  link.g.setAttribute('transform','translate('+a.x+' '+a.y+') rotate('+(Math.atan2(dy,dx)*180/Math.PI)+')');
  link.shaft.setAttribute('transform','scale('+Math.hypot(dx,dy)+' 1)');
}
function limbJoint(a,b,length,bend) {
  const dx=b.x-a.x,dy=b.y-a.y,dist=Math.max(.001,Math.hypot(dx,dy));
  const height=Math.sqrt(Math.max(2,length*length-dist*dist*.25));
  return {x:(a.x+b.x)*.5-bend*dy/dist*height, y:(a.y+b.y)*.5+bend*dx/dist*height};
}
function makeLeg(layer,side,c,s,m) {
  const p=node(layer,'g'),far=side==='far';
  const upper=makeSegment(p,s.leg,m,far),lower=makeSegment(p,s.leg*.77,m,far);
  const thick=c==='tank';
  const toe=node(p,'g');
  rect(toe,thick?-7:-4.5,-6,thick?14:9,7,2.8,far?m.dark:m.metal,m.edge,.8);
  const g=node(p,'g',{'data-courier-foot':side});
  const d=thick?'M-10 -9 L-7 -12 L2 -11 L4 -7 L12 -6 L15 -2 L12 0 H-10Z':
    c==='reginald'?'M-5 -8 H0 L3 -3 L11 -2 Q14 0 10 1 H-6Z':
    c==='zip'?'M-7 -7 Q-3 -11 2 -7 L4 -4 Q10 -5 12 -1 Q9 1 -6 1Z':
    'M-7 -8 H1 L4 -5 H9 L12 -2 L11 0 H-7Z';
  path(g,d,far?m.dark:m.shell,m.edge,1);
  path(g,thick?'M-9 -1 H11 L13 -2 L12 0 H-10Z':'M-5 -.7 H8 L9 -.3 L8 .2 H-5Z',far?m.edge:m.shade);
  path(g,thick?'M-6 -9 H1 L3 -6 H7':'M-4 -6 H0 L2 -4','none',far?m.metal:m.light,.73);
  return {upper,lower,g,toe};
}
function makeArm(layer,side,c,s,m) {
  const p=node(layer,'g'),far=side==='far',upper=makeSegment(p,s.arm,m,far),lower=makeSegment(p,s.arm*.83,m,far);
  const hand=node(p,'g',{'data-courier-hand':side});
  const size=c==='tank'?1.42:c==='reginald'?.77:c==='zip'?.80:1;
  const palm=node(hand,'g',{transform:'scale('+size+')'});
  path(palm,'M-8 -4.5 Q-4 -6 -1.5 -3 L-1 -1 L-4 1.8 L-8 2.5Z',far?m.metal:m.shell,m.edge,.8);
  const fingers=node(palm,'g');
  path(fingers,'M-4 -2 L-1 -3 L1 -.3 M-3.5 1.6 L-.6 1.9 L.8 .2','none',m.trim,1.5);
  const knuckles=node(palm,'g');
  path(knuckles,'M-5 0 L-1.8 .5 M-5 1.5 L-2.5 2','none',m.edge,.8);
  const fineGrip=node(palm,'g',{opacity:0});
  if(c==='tank'){
    path(fineGrip,'M-7 -3 Q-6 -9 -3 -9 L1 -8 L2 -6 L.6 -.2 M-6 2 Q-5 6 -1 5 L1 3 L.8 .2','none',m.edge,2.8);
    path(fineGrip,'M-7 -3 Q-6 -9 -3 -9 L1 -8 L2 -6 L.6 -.2 M-6 2 Q-5 6 -1 5 L1 3 L.8 .2','none',m.light,1.45);
  }
  return {upper,lower,hand,knuckles,fingers,fineGrip,size};
}
let nextCourierId=0;
export function mountCourier({actorLayer,handLayer=actorLayer,feederClip=null,geometry=COURIER_GEOMETRY,courier,variant='normal',reducedMotion=false}) {
  const s=SPECS[courier];
  if(!s||!Object.hasOwn(COURIER_VARIANTS[courier],variant))throw new RangeError('Unknown courier choreography');
  const id='av20-courier-'+(++nextCourierId),actor=node(actorLayer,'g',{'data-courier-actor':courier,'pointer-events':'none','aria-hidden':true,display:'none'});
  const overlay=node(handLayer,'g',{'data-courier-overlay':courier,'pointer-events':'none','aria-hidden':true,display:'none'});
  const defs=node(actor,'defs');
  const shine=node(defs,'radialGradient',{id:id+'-shine',cx:'28%',cy:'18%',r:'80%'});
  node(shine,'stop',{offset:'0%','stop-color':'#fffbea','stop-opacity':'.8'});
  node(shine,'stop',{offset:'48%','stop-color':s.lit,'stop-opacity':'.36'});
  node(shine,'stop',{offset:'100%','stop-color':s.lit,'stop-opacity':'0'});
  const m={edge:'#53645c',dark:s.dark,eye:s.eye,light:s.lit,shine:'url(#'+id+'-shine)',
    shade:paint(defs,id+'-shade',[['0%',s.body],['53%',s.dark],['100%','#283331']],true),
    glass:paint(defs,id+'-glass',[['0%','#425953'],['30%','#263f40'],['67%','#192d2e'],['100%','#203336']],true),
    shell:enamel(defs,id+'-enamel',s),
    trim:paint(defs,id+'-trim',[['0%','#71837b'],['28%','#e8ddbd'],['52%','#b49f77'],['74%','#e5d8b9'],['100%','#71684f']]),
    metal:paint(defs,id+'-metal',[['0%','#4f5b58'],['30%',s.steel],['46%','#cfdbcb'],['68%',s.steel],['100%','#465855']])};
  const legs=['far','near'].map(side=>makeLeg(actor,side,courier,s,m));
  const hipChassis=node(actor,'g');
  path(hipChassis,'M-10 -5 H9 L11 0 L6 5 H-7 L-11 0Z',m.metal,m.edge,1);
  const farArm=makeArm(actor,'far',courier,s,m);
  const torso=node(actor,'g');makeHull(torso,courier,m);
  const neck=node(actor,'g');rect(neck,-3,-7,6,15,2,m.metal,m.edge,.8);
  // Between the two three-quarter views the courier looks through the camera-facing
  // view. Keep that full shell, front toe pads and shoulder spacing at the pivot.
  const head=node(actor,'g'),eyes=makeHead(head,courier,m);
  const paperMask=node(overlay,'g');
  if(feederClip)paperMask.setAttribute('clip-path',feederClip);
  const sheet=node(paperMask,'g',{'data-courier-paper':'true'});
  const {edgeX:ex,edgeY:ey,sheetLength:len}=geometry;
  path(sheet,'M'+(-len-ex)+' '+(-ey)+' L'+(-ex)+' '+(-ey)+' L'+ex+' '+ey+' H'+(-len+ex)+'Z','#f8efd7','#756f5d',.85);
  path(sheet,'M-46 -7 H-20 M-44 -3 H-13 M-39 5 H-22','none','#b3a78f',.85);
  path(sheet,'M-16 -8 h7 l1.6 4 h-7Z','#588278');
  const nearArm=makeArm(overlay,'near',courier,s,m);
  const cloth=node(overlay,'g',{'data-courier-cloth':'true',display:'none'});
  // The folded coral polishing cloth keeps its own color against the cream page.
  path(cloth,'M-4 -5 L5 -7 L14 -1 L9 7 L5 6 L1 9 L-4 4Z','#c86852','#703e36',.95);
  path(cloth,'M-2 2 L1 6 L5 3 L9 4 L12 -.5','none','#f5b578',1.4);
  path(cloth,'M-2 -3 L5 1 L3 4','none','#9a493f',1.15);
  const arms=[farArm,nearArm];
  const photo=mountCourierPhoto({actor,overlay,defs,id,courier,beforeNear:cloth,
    fallbackRear:[...legs.map(leg=>leg.g.parentNode),hipChassis,farArm.hand.parentNode,torso,neck,head],
    fallbackNear:[nearArm.hand.parentNode]});
  const transform=(el,x,y,rotation,scale=1)=>el.setAttribute('transform','translate('+x+' '+y+') rotate('+rotation+') scale('+scale*CAST_SCALE+' '+CAST_SCALE+')');
  return {
    sample(progress) {
      const f=courierFrame({courier,variant,progress,geometry,reducedMotion});
      actor.setAttribute('display',f.visible?'inline':'none');overlay.setAttribute('display',f.visible?'inline':'none');
      actor.setAttribute('data-courier-phase',f.phase);actor.setAttribute('data-courier-beat',f.beat);
      if(!f.visible)return f;
      const b=f.body, direction=b.facing>=0?1:-1;
      const front=Math.sin(b.turn*Math.PI), photoJoints=[];
      for(let i=0;i<2;i++) {
        const foot=f.feet[i],leg=legs[i],ankle={x:foot.x-1.5*direction*CAST_SCALE,y:foot.y-6*CAST_SCALE};
        const knee=limbJoint(b.hips[i],ankle,s.hip*.51*CAST_SCALE,-b.facing);
        knee.x+=(i?4:-4)*front;
        segmentPose(leg.upper,b.hips[i],knee);segmentPose(leg.lower,knee,ankle);
        transform(leg.toe,foot.x,foot.y,0);leg.toe.setAttribute('opacity',String(front));
        transform(leg.g,foot.x,foot.y,foot.angle,b.facing);
        leg.g.setAttribute('data-planted',String(foot.planted));
        const grip=f.hands[i],arm=arms[i],wrist={x:grip.x-6.7*arm.size*b.facing*CAST_SCALE,y:grip.y-1.4*CAST_SCALE};
        const elbow=limbJoint(b.shoulders[i],wrist,(i===0?s.shoulder*.405:s.shoulder*.36)*CAST_SCALE,b.facing);
        photoJoints.push({ankle,knee,wrist,elbow});
        segmentPose(arm.upper,b.shoulders[i],elbow);segmentPose(arm.lower,elbow,wrist);
        transform(arm.hand,grip.x,grip.y,0,b.facing);
        arm.hand.setAttribute('data-pinch',String(grip.pinch));
        arm.knuckles.setAttribute('opacity',String(1-grip.delicate));
        if(courier==='tank'){arm.fingers.setAttribute('opacity',String(1-grip.delicate));arm.fineGrip.setAttribute('opacity',String(grip.delicate));}
      }
      const chassisWidth=s.width*(.91+.09*front);
      transform(hipChassis,b.hip.x,b.hip.y,b.lean,chassisWidth);
      transform(torso,b.hip.x+1.5*b.facing,b.hip.y,b.lean-2*b.facing,chassisWidth);
      const neckPos=mix(b.head,{x:(b.shoulders[0].x+b.shoulders[1].x)/2,y:b.shoulders[0].y},.61);
      transform(neck,neckPos.x,neckPos.y,b.lean,.9+.1*front);
      // Parallax between the fixed-depth housing, its neck and the optics turns
      // the gaze without flattening or cross-fading an opaque metal silhouette.
      transform(head,b.head.x+3*b.facing,b.head.y,b.headAngle-3*b.facing,.87+.13*front);
      eyes.setAttribute('transform','translate('+(b.look*b.facing*2.6)+' '+(f.phase==='contact'?1.25:0)+')');
      sheet.setAttribute('transform','translate('+f.paper.tip.x+' '+f.paper.tip.y+') rotate('+f.paper.angle+')');
      sheet.setAttribute('display',f.paper.visible?'inline':'none');sheet.setAttribute('data-owner',f.paper.owner);
      cloth.setAttribute('display',f.cloth?'inline':'none');
      photo.sample({frame:f,joints:photoJoints,frontFacing:front,floorY:geometry.groundY});
      if(f.cloth)cloth.setAttribute('transform','translate('+f.hands[1].x+' '+f.hands[1].y+') rotate(6) scale('+f.clothProgress+')');
      return f;
    },
    dispose(){photo.dispose();overlay.remove();actor.remove();}
  };
}
