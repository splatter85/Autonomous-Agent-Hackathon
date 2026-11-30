// Original felt, straw and oilskin Western hats. Each crown and brim is drawn
// in a 100-unit frame. The mounting origin is the middle of the seated band.
const NS = 'http://www.w3.org/2000/svg';
const crest = {
  pixel:'M-29 -7 Q-28 -19 -23 -28 Q-18 -35 -11 -31 L-5 -27 Q-1 -25 3 -29 Q10 -36 18 -32 Q26 -29 28 -8Z',
  nexus:'M-27 -8 Q-26 -24 -22 -32 Q-16 -38 -9 -33 Q-4 -30 1 -33 Q6 -38 13 -35 Q22 -34 24 -26 L28 -8Z',
  atlas:'M-32 -6 L-29 -18 Q-24 -25 -10 -27 Q5 -29 19 -25 L27 -22 L32 -8Z',
  aureus:'M-28 -7 L-25 -23 Q-22 -35 -15 -38 Q-9 -42 -3 -35 Q0 -32 4 -34 Q10 -40 18 -35 Q23 -32 24 -24 L28 -8Z',
  lark:'M-27 -8 L-23 -26 Q-22 -34 -15 -34 L-7 -29 Q-3 -26 0 -30 L8 -38 Q12 -40 18 -33 L27 -8Z',
  spool:'M-30 -8 Q-29 -17 -27 -23 Q-25 -29 -15 -31 Q3 -34 19 -31 Q26 -29 29 -24 L31 -12 L26 -9 L24 -13 L21 -12 L22 -8Z',
  pip:'M-28 -7 L-25 -22 Q-22 -31 -14 -30 L-6 -25 Q-3 -23 2 -28 Q10 -35 17 -29 Q23 -27 27 -8Z',
  bell:'M-28 -8 L-24 -24 Q-21 -33 -14 -35 Q-8 -36 -4 -31 Q0 -27 4 -32 Q9 -38 17 -34 Q23 -31 25 -23 L28 -8Z'
};
const brim = {
  pixel:'M-50 -10 Q-48 -14 -39 -12 Q-24 -8 -8 -9 Q13 -10 31 -12 Q41 -14 50 -19 Q53 -11 43 -4 Q28 4 4 4 Q-23 5 -41 0 Q-49 -2 -50 -10Z',
  nexus:'M-50 -13 Q-43 -16 -34 -12 Q-22 -6 -4 -8 Q14 -10 31 -12 Q45 -15 50 -22 Q52 -15 43 -6 Q31 3 8 4 Q-15 6 -36 0 Q-47 -4 -50 -13Z',
  atlas:'M-50 -5 Q-50 -11 -38 -12 Q-21 -9 0 -9 Q19 -10 35 -12 Q45 -14 50 -13 Q48 -6 39 -2 Q20 3 1 4 Q-20 4 -38 1 Q-48 0 -50 -5Z',
  aureus:'M-50 -14 Q-46 -17 -39 -14 Q-25 -8 -7 -8 Q13 -8 30 -12 Q43 -16 48 -24 Q53 -19 49 -12 Q43 -4 29 1 Q5 7 -18 3 Q-42 1 -50 -14Z',
  lark:'M-50 -8 L-44 -12 Q-34 -11 -24 -8 Q-2 -5 24 -11 Q43 -15 49 -23 Q52 -17 46 -10 Q39 -1 22 2 Q-1 7 -26 2 Q-44 0 -50 -8Z',
  spool:'M-50 -11 Q-45 -15 -34 -11 Q-18 -8 0 -9 Q15 -9 28 -13 L32 -18 L36 -16 L39 -18 Q47 -21 50 -18 Q50 -12 40 -5 Q25 4 3 4 Q-27 6 -42 -2Z',
  pip:'M-49 -19 Q-45 -17 -39 -13 Q-24 -7 -4 -7 Q16 -8 31 -12 Q43 -15 49 -17 Q51 -12 44 -6 Q32 4 10 4 Q-13 7 -32 2 Q-44 0 -49 -9Z',
  bell:'M-50 -13 Q-44 -16 -35 -12 Q-24 -8 -3 -8 Q19 -9 36 -15 L49 -21 Q52 -16 47 -10 Q34 3 10 4 Q-13 6 -33 1 Q-46 -3 -50 -13Z'
};
// Size, actual left/right brim grip and finish (highlight, felt, shadow, band, trim).
const styles = {
  pixel:[276,[-42,-4],[43,-6],['#e6c78c','#bf9254','#785330','#38625e','#e3c779']],
  nexus:[143,[-42,-6],[43,-8],['#e3ddd0','#b6af9d','#736e66','#464e59','#bdc9c8']],
  atlas:[206,[-41,-4],[43,-5],['#b89a73','#77563e','#3c3029','#384742','#c59453']],
  aureus:[151,[-44,-8],[45,-10],['#ae7952','#704a36','#392b26','#433b30','#d7ae5f']],
  lark:[78,[-42,-4],[44,-10],['#ddb77d','#a77c4d','#624c36','#4b6563','#f1d298']],
  spool:[86,[-43,-5],[42,-7],['#d1bd88','#a38c58','#645738','#536c68','#e5ca89']],
  pip:[80,[-43,-6],[42,-6],['#c88868','#a95d42','#693e30','#593e37','#e1b66e']],
  bell:[90,[-43,-6],[43,-8],['#a2a9a0','#65746d','#38443f','#4e3c31','#d5b76b']]
};
const point=(pair,scale)=>Object.freeze({x:pair[0]*scale,y:pair[1]*scale});
const specs=Object.fromEntries(Object.entries(styles).map(([name,[width,left,right]])=>{
  const scale=width/100, grips=Object.freeze({left:point(left,scale),right:point(right,scale)});
  return [name,Object.freeze({design:name,width,brim:grips.right,grips})];
}));
export const COWBOY_HAT_DESIGNS=Object.freeze(['pixel','nexus','atlas','aureus','lark','spool','pip']);
export function cowboyHatSpec(design){
  if(!Object.hasOwn(specs,design))throw new RangeError('Unknown hat design '+design);
  return specs[design];
}

let serial=0;
function add(parent,tag,attrs={}){
  const n=parent.ownerDocument.createElementNS(NS,tag);
  for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));
  parent.append(n);return n;
}
function shape(parent,d,fill,stroke='none',width=.7){
  return add(parent,'path',{d,fill,stroke,'stroke-width':width,'stroke-linejoin':'round','stroke-linecap':'round'});
}
function gradient(defs,id,colors,x2,y2){
  const g=add(defs,'linearGradient',{id,x1:'0%',y1:'0%',x2,y2});
  colors.forEach(([at,color])=>add(g,'stop',{offset:at,'stop-color':color}));
  return 'url(#'+id+')';
}
function badge(g,design,trim,band){
  if(design==='bell'){
    shape(g,'M9 -16 L10.5 -12.8 L14.3 -13 L12.7 -10 L14.8 -7.5 L11 -7.5 L9 -4.8 L7.4 -8 L3.8 -8.3 L6.2 -10.6 L4.9 -13.7 L8 -12.8Z',trim,'#463f31',.6);
    add(g,'circle',{cx:9.4,cy:-10,r:1.8,fill:'#8f8258'});
  }else if(design==='atlas'){
    for(const x of [9,13,17]){shape(g,'M'+x+' -18 l2 -.6 l-.5 3 l-2 .5 Z',band); }
    shape(g,'M-13 -12 L-9 -12 L-8 -6 L-12 -6Z',trim,'#4d3e32',.6);
  }else if(design==='aureus'){
    shape(g,'M3 -10 L8 -14 L14 -10 L8 -6Z',trim,'#493d2d',.7);
    shape(g,'M6 -10 L8 -12 L11 -10 L8 -8Z',band);
  }else if(design==='lark'||design==='pip'){
    shape(g,'M9 -11 L14 -13 L18 -11 L14 -8Z',trim,band,.6);
  }else{
    add(g,'ellipse',{cx:13,cy:-10.4,rx:3.1,ry:2.2,fill:trim,stroke:band,'stroke-width':.8});
    add(g,'circle',{cx:13,cy:-10.5,r:.75,fill:band});
  }
}

export function mountCowboyHat(parent,design){
  const spec=cowboyHatSpec(design);
  const [hi,mid,dark,band,trim]=styles[design][3],prefix='cowboy-'+design+'-'+(++serial)+'-';
  const node=add(parent,'g',{'data-cowboy-hat':design,'pointer-events':'none'});
  const defs=add(node,'defs');
  const felt=gradient(defs,prefix+'felt',[['0%',hi],['35%',mid],['70%',mid],['100%',dark]],'85%','100%');
  const edge=gradient(defs,prefix+'edge',[['0%',dark],['28%',mid],['60%',hi],['100%',mid]],'95%','60%');
  const bandFinish=gradient(defs,prefix+'band',[['0%',dark],['34%',band],['73%',band],['100%',dark]],'100%','20%');
  const art=add(node,'g',{transform:'scale('+spec.width/100+')'});
  shape(art,brim[design],edge,dark,1.2).setAttribute('data-hat-surface','brim');
  const brimClip=add(defs,'clipPath',{id:prefix+'brim',clipPathUnits:'userSpaceOnUse'});
  shape(brimClip,brim[design],'white');
  const fold=add(art,'g',{'clip-path':'url(#'+prefix+'brim)'});
  // Upturned wings expose a darker rolled underside beyond the crown.
  shape(fold,'M24 -2 Q39 -7 51 -20 L53 -5 L30 3 Q16 6 2 5Z',dark).setAttribute('opacity','.38');
  shape(fold,'M-51 -15 Q-44 -7 -31 -3 L-17 1 Q-41 -1 -51 -8Z',dark).setAttribute('opacity','.25');
  shape(fold,'M-29 -6 Q-7 -1 20 -6 L27 -8 Q15 -2 -4 -.9 Q-19 -.8 -29 -4Z',dark).setAttribute('opacity','.33');
  shape(art,'M-45 -7 Q-28 0 -9 1 Q10 3 27 -1 Q37 -3 46 -11','none',hi,1);
  shape(art,crest[design],felt,dark,1.1).setAttribute('data-hat-surface','crown');
  const crownClip=add(defs,'clipPath',{id:prefix+'crown',clipPathUnits:'userSpaceOnUse'});
  shape(crownClip,crest[design],'white');
  const texture=add(art,'g',{'clip-path':'url(#'+prefix+'crown)'});
  shape(texture,'M-22 -30 Q-15 -36 -7 -31 Q-2 -27 4 -30 L10 -34 Q8 -28 2 -26 Q-5 -23 -11 -27 Q-16 -31 -22 -26Z',dark).setAttribute('opacity','.29');
  shape(texture,'M18 -29 Q23 -25 24 -15 L20 -14 Q21 -24 15 -27Z',dark).setAttribute('opacity','.21');
  if(design==='pixel'||design==='spool'){
    const weave=add(defs,'pattern',{id:prefix+'weave',width:5,height:3.8,patternUnits:'userSpaceOnUse'});
    shape(weave,'M-.7 1.2 L1.8 2.7 L4.3 1.4 M2.1 -.4 L4.5 .9 L5.8 .2','none',dark,.42);
    add(texture,'rect',{x:-34,y:-43,width:68,height:40,fill:'url(#'+prefix+'weave)',opacity:.4});
  }else{
    shape(texture,'M-24 -20 Q-20 -34 -11 -34 Q-6 -30 -2 -30','none',hi,1.3);
    shape(texture,'M-24 -16 Q-20 -25 -18 -29','none',hi,.55);
    shape(texture,'M10 -31 Q16 -34 19 -29 Q21 -25 22 -17','none',dark,1.3);
  }
  shape(art,'M-27 -14 Q-8 -10 10 -13 Q21 -14 27 -16 L28 -9 Q12 -5 -7 -5 Q-21 -5 -28 -8Z',bandFinish,dark,.65);
  shape(art,'M-26 -13 Q-6 -9 12 -12 Q20 -13 26 -15','none',trim,.7);
  badge(art,design,trim,band);
  let last='';
  function set({x,y,angle=0,scale=1,scaleX=scale,scaleY=scale}){
    const pose='translate('+x+' '+y+') rotate('+angle+') scale('+scaleX+' '+scaleY+')';
    if(last!==pose){node.setAttribute('transform',pose);last=pose;}
  }
  return {node,brim:spec.brim,grips:spec.grips,set,remove:()=>node.remove()};
}

const clamp=n=>Math.max(0,Math.min(1,n));
const ease=n=>{n=clamp(n);return n*n*(3-2*n);};
const ramp=(v,a,b)=>ease((v-a)/(b-a));
const mix=(a,b,w)=>a+(b-a)*w;
const between=(a,b,w)=>({x:mix(a.x,b.x,w),y:mix(a.y,b.y,w)});
function rotate(p,deg){
  const r=deg*Math.PI/180,c=Math.cos(r),s=Math.sin(r);
  return {x:c*p.x-s*p.y,y:s*p.x+c*p.y};
}

/** Local-body physical frames. The hat turns edge-on as it enters the hip stow. */
export function colleagueHatFrame({design,side,progress,baseTilt=0,shoulder,hip,neck,crown,rest}){
  const t=clamp(progress),sign=side==='left'?-1:1,brim=cowboyHatSpec(design).grips[side];
  const seated=t>=.72,carried=t>=.18&&!seated;
  const tuck=ramp(t,.24,.62)*(1-ramp(t,.79,.98));
  const tuckAngle=design==='lark'&&side==='right'?34:22;
  const tilt=mix(baseTilt,sign*tuckAngle,tuck);
  const seatOffset=rotate({x:crown.x+brim.x,y:crown.y+brim.y-neck},tilt);
  const seatGrip={x:seatOffset.x,y:neck+seatOffset.y};
  const hipOrigin={x:sign*10,y:-hip-8};
  const folded=.18,hipGrip={x:hipOrigin.x+folded*brim.x,y:hipOrigin.y+brim.y};
  const via={x:sign*(shoulder[0]+34),y:shoulder[1]-18};
  const grip=t<.18?between(rest,hipGrip,ramp(t,0,.18)):
    t<.46?between(hipGrip,via,ramp(t,.18,.46)):
    t<.72?between(via,seatGrip,ramp(t,.46,.72)):
    t<.85?between(seatGrip,via,ramp(t,.72,.85)):between(via,rest,ramp(t,.85,1));
  const angle=mix(0,tilt,ramp(t,.40,.72));
  const scaleX=mix(folded,1,ramp(t,.50,.70));
  const edge=rotate({x:brim.x*scaleX,y:brim.y},angle);
  const place=seated?{...crown,angle:0}:carried?{x:-edge.x,y:-edge.y,angle,scaleX,scaleY:1}:
    {...hipOrigin,angle:0,scaleX:folded,scaleY:1};
  return {grip,tilt,place,owner:seated?'head':carried?side:'stow'};
}

/** One per physical colleague. The host supplies wardrobe eligibility after its
 * own greeting, transport, cup and prop poses. Time comes from the scene clock. */
export function createColleagueWardrobe({design,geometry,stow,head,handLayers,restHand,driveHand,restoreHand,tiltHead}){
  let hat=null,p=0,side=null,lastTime=null;
  const duration=1880;
  function mountAt(parent,pose){
    if(hat.node.parentNode!==parent)parent.append(hat.node);
    hat.set(pose);
  }
  function clear(){
    if(side)restoreHand(side);
    hat?.remove();hat=null;side=null;p=0;lastTime=null;
    tiltHead(null);
  }
  function update({time,wanted,freeHands=[],baseTilt=0,canStart=true}){
    if(!Number.isFinite(time))throw new TypeError('A scene time is required for colleague headwear.');
    const dt=lastTime===null?0:Math.max(0,time-lastTime);lastTime=time;
    const available=name=>freeHands.includes(name);
    if(side&&!available(side)){
      // Existing cup, pole, table and greeting ownership takes precedence.
      restoreHand(side);side=null;p=p>=.72?1:0;tiltHead(null);
      if(p===0){hat?.remove();hat=null;}
    }
    const goal=wanted?1:0;
    const needsHand=p!==goal;
    let started=false;
    if(needsHand&&!side&&canStart){
      side=['right','left'].find(available)??null;
      if(side){started=true;hat??=mountCowboyHat(stow,design);}
    }
    if(side){
      if(!started)p=clamp(p+(wanted?1:-1)*dt/duration);
      if(p!==goal||started){
        const f=colleagueHatFrame({...geometry,design,side,progress:p,baseTilt,rest:restHand(side)});
        tiltHead(f.tilt);
        driveHand(side,f.grip,f.owner===side?'hat':'relax');
        const layer=f.owner==='head'?head:f.owner==='stow'?stow:handLayers[side];
        mountAt(layer,f.place);
        hat.node.setAttribute('data-wardrobe-owner',f.owner);
        return {state:wanted?'donning':'removing',owner:f.owner,side,progress:p};
      }
      restoreHand(side);side=null;
    }
    tiltHead(null);
    if(p===1&&hat){
      mountAt(head,{...geometry.crown,angle:0});
      hat.node.setAttribute('data-wardrobe-owner','head');
      return {state:'worn',owner:'head',side:null,progress:1};
    }
    if(p===0&&hat){hat.remove();hat=null;}
    return {state:'stowed',owner:null,side:null,progress:0};
  }
  return {update,clear};
}
